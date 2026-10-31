"""ROS 2 adapter for the checksummed R1 USB-serial protocol."""

import math
import json
import time
import hashlib
from collections import deque
from pathlib import Path

import rclpy
from rcl_interfaces.msg import IntegerRange, ParameterDescriptor, SetParametersResult
from rclpy.parameter import Parameter
from std_msgs.msg import Bool, Float32, Int32
from std_srvs.srv import Trigger
from serial import SerialException

from .cmd_vel_uart import CmdVelUART
from .imu_receiver import ImuReceiver
from .protocol import ProtocolError, decode_frame, encode_frame, parse_telemetry
from .ultrasonic_guard import UltrasonicGuard
from .ultrasonic_diagnostics import UltrasonicDiagnostics
from .ultrasonic_measurements import parse_measurements
from .commissioning_authorization import AuthorizationGate, read_private_file, read_token, approval_file_status, MANUAL_OPEN_LOOP
from .commissioning_authorization import COMMAND_PROFILES, NAV_SCOPE, WEB_020_PROFILE, selected_navigation_map_sha
from .optional_ultrasonic import OPTIONAL, LEGACY, optional, optional_tel, unavailable_snapshot


PWM_MIN_ACTIVE = 110
PWM_DEFAULT = 120
PWM_MAX_MAPPING = 140
MOTION_START_ZERO_TIMEOUT = .25


def trace_motion(node, event, **details):
    """Bounded wire-order evidence only; never interprets encoder/physical motion."""
    history=getattr(node,'_motion_uart_trace',None)
    if history is None:
        history=node._motion_uart_trace=deque(maxlen=16)
    history.append({'at_mono':time.monotonic(),'event':event,**details})


def lock_transport_motion(node, reason):
    """Revoke cached commands and release window after a wire/epoch fault."""
    urgent_stop = any(node.latest_command)
    if reason in ('MCU_STOP_DURING_MOTION','MCU_START_ZERO_HANDSHAKE_TIMEOUT'):
        node._motion_stop_evidence={'reason':reason,'at_mono':time.monotonic(),
            'sample':dict(getattr(node,'_commissioning_stationary',None) or {}),
            'wire_events':list(getattr(node,'_motion_uart_trace',()))}
        if urgent_stop or getattr(getattr(node,'commissioning_gate',None),'motion_authorized',False):
            node.get_logger().warning('Motion STOP evidence: '+json.dumps(node._motion_stop_evidence,allow_nan=False))
    node._motion_zero_barrier = None
    node._motion_zero_ack_at = None
    node._manual_started_at = None
    node._manual_in_motion = False
    node.latest_command = (0., 0.)
    node.last_cmd_time = None
    node.watchdog_stop_sent = False  # A failed STOP must remain retryable.
    node._stop_confirmation_pending = True
    node._stop_ack_sequence = None
    if not optional(node):
        node.ultrasonic_guard.latched = True
        node.ultrasonic_guard.reason = reason
        node.ultrasonic_guard.clear_since = None
    gate = getattr(node, 'commissioning_gate', None)
    if gate is not None:
        urgent_stop = urgent_stop or gate.commissioned or gate.motion_authorized
        gate.revoke(reason, invalidate_connection=reason.startswith((
            'ESP32_BOOT', 'UART_RECONNECT', 'UART_READ_FAILED', 'UART_WRITE_FAILED', 'UST_ORDER_INVALID')))
        if not optional(node):node.ultrasonic_guard.hardware_verified = False
        # Repeated ERRs on an already revoked epoch use the existing bounded
        # watchdog retry; only a new permission/motion loss needs urgent STOP.
        node._revocation_stop_pending = getattr(node, '_revocation_stop_pending', False) or urgent_stop


def commissioning_source_fingerprint():
    digest = hashlib.sha256()
    directory = Path(__file__).resolve().parent
    for name in ('cmd_vel_usb.py', 'cmd_vel_uart.py', 'ultrasonic_guard.py',
                 'ultrasonic_measurements.py', 'protocol.py', 'ultrasonic_diagnostics.py',
                 'commissioning_authorization.py', 'optional_ultrasonic.py'):
        digest.update(name.encode()+b'\0'+(directory/name).read_bytes())
    return digest.hexdigest()


def validate_mapping_pwm(value):
    """Return true only for integer PWM values allowed during mapping."""
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and PWM_MIN_ACTIVE <= value <= PWM_MAX_MAPPING
    )


class CmdVelUSB(CmdVelUART):
    """Reuse odometry/watchdog behavior while replacing the legacy wire codec."""

    def __init__(self):
        self._manual_started_at = None
        self._manual_in_motion = False
        self._motion_zero_barrier = None
        self._motion_zero_ack_at = None
        self._motion_uart_trace = deque(maxlen=16)
        self._motion_stop_evidence = None
        self.tx_sequence = 0
        self.ultrasonic_role = OPTIONAL
        self.mapping_pwm = PWM_DEFAULT
        self.ultrasonic_guard = UltrasonicGuard()
        self.ultrasonic_diagnostics = UltrasonicDiagnostics()
        self.commissioning_gate = AuthorizationGate(
            Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
            commissioning_source_fingerprint())
        self._commissioning_stationary = None
        self._revocation_stop_pending = False
        self._last_stop_sent_mono = self._last_stop_ack_mono = None
        self._command_owner_fault = False
        super().__init__('cmd_vel_usb')
        self.ultrasonic_role = str(self.declare_parameter('ultrasonic_role', OPTIONAL,
            ParameterDescriptor(read_only=True, description='Optional telemetry does not grant motion; supervised manual requires signed approval; legacy interlock retained')).value)
        if self.ultrasonic_role not in (OPTIONAL, LEGACY):
            raise ValueError('Unknown ultrasonic role; refusing startup')
        self.require_command_arbiter = bool(self.declare_parameter(
            'require_command_arbiter', False, ParameterDescriptor(read_only=True,
                description='Migration boundary: only root totet_command_arbiter may own cmd_vel')).value)
        if self.require_command_arbiter and self.resolve_topic_name('/cmd_vel') != '/cmd_vel':
            raise ValueError('Arbiter command boundary cannot be remapped')
        # No runtime/Web switch may bypass operator-approved commissioning.
        self.ultrasonic_guard.hardware_verified = bool(self.declare_parameter(
            'ultrasonic_hardware_verified', False,
            ParameterDescriptor(read_only=True, description='Commissioning gate remains false; launch overrides cannot replace approved physical evidence'),
            ignore_override=True,
        ).value)
        if optional(self):
            self.get_logger().warning('Optional ultrasonic telemetry; motion requires signed MANUAL_SUPERVISED approval and explicit ARM')
        elif not self.ultrasonic_guard.hardware_verified:
            self.get_logger().warning('Ultrasonic hardware not commissioned: motion locked at UART; do not bypass commissioning to ARM')
        self.imu_receiver = ImuReceiver(self)
        private_paths = ParameterDescriptor(read_only=True,
            description='Operator-provisioned private file; empty means disabled. No automatic approval.')
        self._commissioning_key_path = str(self.declare_parameter(
            'commissioning_key_path', '', private_paths).value)
        self._commissioning_certificate_path = str(self.declare_parameter(
            'commissioning_certificate_path', '', private_paths).value)
        self._motion_certificate_path = str(self.declare_parameter(
            'motion_certificate_path', '', private_paths).value)
        if self._commissioning_key_path and not optional(self):
            try:
                key = read_private_file(self._commissioning_key_path, 32)
                if len(key) != 32:
                    raise ValueError('Operator key must be exactly32bytes')
                self.commissioning_gate.key = key
            except (OSError, ValueError) as error:
                self.get_logger().error('Commissioning key unavailable; gate locked: '+str(error)[:160])
        descriptor = ParameterDescriptor(
            description='Temporary 1 kHz mapping-mode PWM ceiling',
            integer_range=[IntegerRange(
                from_value=PWM_MIN_ACTIVE,
                to_value=PWM_MAX_MAPPING,
                step=1,
            )],
        )
        self.mapping_pwm = int(self.declare_parameter(
            'mapping_pwm', PWM_DEFAULT, descriptor
        ).value)
        if not validate_mapping_pwm(self.mapping_pwm):
            raise ValueError(
                f'mapping_pwm must be {PWM_MIN_ACTIVE}..{PWM_MAX_MAPPING}'
            )
        self.add_on_set_parameters_callback(self.set_parameters_callback)
        self.left_pwm_publisher = self.create_publisher(
            Int32, '/motor_pwm_left', 10
        )
        self.right_pwm_publisher = self.create_publisher(
            Int32, '/motor_pwm_right', 10
        )
        self.applied_mapping_pwm_publisher = self.create_publisher(
            Int32, '/mapping_pwm_applied', 10
        )
        self.pwm_frequency_publisher = self.create_publisher(
            Int32, '/motor_pwm_frequency_hz', 10
        )
        self.get_logger().info(
            f'Mapping PWM policy: 1000 Hz, active={PWM_MIN_ACTIVE}..'
            f'{self.mapping_pwm}, hard_max={PWM_MAX_MAPPING}'
        )
        self.create_service(Trigger, '/ultrasonic/status', self.ultrasonic_status)
        self.create_service(Trigger, '/robot/safety_status', self.robot_safety_status)
        self.create_service(Trigger, '/robot/authorize_motion', self.manual_authorize_motion)
        self.create_service(Trigger, '/robot/revoke_motion', self.commissioning_revoke)
        self.create_service(Trigger, '/ultrasonic/acknowledge', self.ultrasonic_acknowledge)
        self.create_service(Trigger, '/ultrasonic/commission', self.commissioning_activate)
        self.create_service(Trigger, '/ultrasonic/authorize_motion', self.commissioning_authorize_motion)
        self.create_service(Trigger, '/ultrasonic/revoke_commissioning', self.commissioning_revoke)
        self.create_timer(.02, self.ultrasonic_stop_timer)
        # Explicit SI adapters in the same node; preserve all legacy mm topics.
        self.ultrasonic_si_publishers = {name: self.create_publisher(
            Float32, '/ultrasonic/'+name+'/distance_m', 10)
            for name in ('left', 'center', 'right')}

    def ultrasonic_status(self, request, response):
        self.refresh_commissioning()
        response.success = True
        try:
            status = self.ultrasonic_guard.snapshot()
            status['telemetry_diagnostics'] = self.ultrasonic_diagnostics.snapshot()
        except (ValueError, TypeError, AttributeError, RuntimeError):
            if not optional(self):raise
            status = unavailable_snapshot()
        status['ultrasonic_role'] = getattr(self, 'ultrasonic_role', LEGACY)
        gate = getattr(self, 'commissioning_gate', None)
        if optional(self):
            status['commissioning'] = {'required':False,'commissioned':False,
                'motion_authorized':False,'context':gate.context() if gate else {},
                'reason':'NOT_REQUIRED_FOR_OPTIONAL_TELEMETRY','arm_action_sent':False}
        elif gate is not None:
            status['commissioning'] = gate.snapshot()
            status['commissioning']['approval_files'] = {
                'key':approval_file_status(getattr(self,'_commissioning_key_path',''),32,exact_size=32),
                'commissioning':approval_file_status(getattr(self,'_commissioning_certificate_path',''),8192),
                'motion':approval_file_status(getattr(self,'_motion_certificate_path',''),8192)}
        error_at = getattr(self, '_esp32_error_at', None)
        status['uart'] = {
            'command_protocol': 'R1',
            'esp32_error_count': getattr(self, '_esp32_error_count', 0),
            'last_error': getattr(self, '_esp32_error', None),
            'last_error_sequence': getattr(self, '_esp32_error_sequence', None),
            'last_error_age_sec': None if error_at is None else max(0., time.monotonic()-error_at),
            'stop_retry_period_sec': .5,
            'stop_confirmation_pending': getattr(self, '_stop_confirmation_pending', False),
        }
        status['stop_transaction'] = {
            'last_stop_sent_mono': getattr(self, '_last_stop_sent_mono', None),
            'last_stop_ack_mono': getattr(self, '_last_stop_ack_mono', None),
            'stationary_verified': self.commissioning_stationary_verified(),
        }
        status['command_boundary'] = {'require_arbiter': getattr(self, 'require_command_arbiter', False),
                                      'owner_fault': getattr(self, '_command_owner_fault', False)}
        response.message = json.dumps(status, allow_nan=False)
        return response

    def robot_safety_status(self, request, response):
        """Transport/STOP endpoint independent of optional sensor availability."""
        if not optional(self):
            return self.ultrasonic_status(request, response)
        self.refresh_commissioning()
        gate = getattr(self, 'commissioning_gate', None)
        permitted = self.motor_interlock_clear()
        response.success = True
        response.message = json.dumps({
            'version':1,'ultrasonic_role':OPTIONAL,'context':gate.context() if gate else {},
            'motion_permitted':permitted,'motion_blocker':None if permitted else 'MANUAL_APPROVAL_OR_TRANSPORT_PENDING',
            'manual_approval':gate.manual_snapshot() if gate else {'authorized':False},
            'core_telemetry_fresh':self.manual_core_healthy(),
            'uart':{'command_protocol':'R1','stop_confirmation_pending':getattr(self,'_stop_confirmation_pending',True)},
            'stop_transaction':{'last_stop_sent_mono':getattr(self,'_last_stop_sent_mono',None),
                'last_stop_ack_mono':getattr(self,'_last_stop_ack_mono',None),
                'stationary_verified':self.commissioning_stationary_verified(),
                'manual_start_ready':self.manual_start_ready(),
                'navigation_start_ready':bool(gate and gate.manual_scope==NAV_SCOPE and gate.manual_permission('NAV2') and self.commissioning_stationary_verified() and self.manual_stop_transport_ready()),
                'motion_zero_pending':getattr(self,'_motion_zero_barrier',None) is not None,
                'last_motion_stop':getattr(self,'_motion_stop_evidence',None)},
            'odometry_validation':'VERIFIED_BY_SIGNED_NAV_REVIEW' if gate and gate.manual_scope==NAV_SCOPE and gate.manual_permission('NAV2') else 'ENCODER_DEFERRED_NOT_VERIFIED' if gate and gate.manual_control_mode == MANUAL_OPEN_LOOP else 'UNKNOWN',
            'command_boundary':{'require_arbiter':getattr(self,'require_command_arbiter',False),
                'owner_fault':getattr(self,'_command_owner_fault',False)}},allow_nan=False)
        return response

    def motor_interlock_clear(self):
        if not optional(self):
            return self.ultrasonic_guard.allow_motion()
        gate = getattr(self, 'commissioning_gate', None)
        return bool(gate and gate.manual_permission() and self.manual_core_healthy()
                    and getattr(self, 'require_command_arbiter', False)
                    and self.command_owner_valid()
                    and ((gate.manual_scope!=NAV_SCOPE and gate.manual_profile!=WEB_020_PROFILE) or (gate.navigation_identity or {}).get('map_sha256')==selected_navigation_map_sha())
                    and getattr(self, '_stop_confirmation_pending', True) is False)

    def manual_core_healthy(self):
        sample = getattr(self, '_commissioning_stationary', None)
        return bool(sample and 0 <= time.monotonic()-sample['at'] <= .5
                    and isinstance(sample.get('safety_stop'), bool)
                    and not (getattr(self, '_manual_in_motion', False)
                        and getattr(self, '_manual_started_at', None) is not None
                        and sample['at'] > self._manual_started_at and sample['safety_stop'] is True)
                    and all(type(sample.get(k)) in (int, float) and math.isfinite(sample[k])
                            for k in ('rpm_left', 'rpm_right', 'pwm_left', 'pwm_right')))

    def manual_authorize_motion(self, request, response):
        """Explicit operator-file review only; never ARM or synthesize approval."""
        approved = False
        rejection = 'MANUAL_AUTHORIZATION_PRECONDITION_FAILED'
        if optional(self) and getattr(self, 'require_command_arbiter', False) and self.command_owner_valid():
            self.refresh_commissioning()
            sent, ack = self._last_stop_sent_mono, self._last_stop_ack_mono
            stationary = self.commissioning_stationary_verified() and all(
                type(x) in (int, float) and math.isfinite(x) for x in (sent, ack))
            stationary = bool(stationary and 0 < sent <= ack)
            independent_stop = self.manual_stop_transport_ready()
            rejection = 'STOP_PROOF_NOT_READY'
            if stationary or independent_stop:
                rejection = 'MANUAL_APPROVAL_REJECTED'
                try:
                    key = read_private_file(self._commissioning_key_path, 32)
                    if len(key) != 32:raise ValueError('Operator key must be exactly32bytes')
                    self.commissioning_gate.key = key
                    token=read_token(self._motion_certificate_path)
                    scope=(token.get('payload') or {}).get('scope') if isinstance(token,dict) else None
                    if scope not in ('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION',NAV_SCOPE):raise ValueError('Invalid manual scope')
                    if (scope==NAV_SCOPE or token['payload'].get('command_profile')==WEB_020_PROFILE) and (token['payload'].get('map_sha256')!=selected_navigation_map_sha()):
                        raise ValueError('Navigation map binding mismatch')
                    approved = self.commissioning_gate.accept(token,
                        scope=scope, stationary=stationary,
                        independent_stop_ready=independent_stop)
                except (OSError, ValueError, TypeError, RecursionError):
                    rejection = 'MANUAL_APPROVAL_FILE_INVALID'
                    self.commissioning_gate.reason = 'Missing/invalid private manual approval file'
        if approved:
            self._open_loop_start_consumed = False
            self.latest_command = (0., 0.)
            self.last_cmd_time = None
            self._stop_confirmation_pending = True
            self.watchdog_stop_sent = self.send_command(0., 0.)
            if not self.watchdog_stop_sent:
                # Approval is not usable until the transport accepts the STOP.
                # Revoke it here as well as on serial exceptions so a missing
                # transport cannot leave a cached manual permission alive.
                lock_transport_motion(self, 'MANUAL_APPROVAL_STOP_WRITE_FAILED')
        response.success = bool(approved and self.watchdog_stop_sent and self.commissioning_gate.manual_permission())
        approval = self.commissioning_gate.manual_snapshot()
        if not approved and rejection == 'STOP_PROOF_NOT_READY':
            # This request never examined the new receipt. Do not return an old
            # grant's expiry as its rejection; retain that history in the gate.
            approval = {**approval, 'reason': 'STOP_PROOF_NOT_READY: fresh current STOP/ACK required'}
        response.message = json.dumps({'grants_arm':False,
            'reason_code':None if response.success else 'MANUAL_APPROVAL_STOP_WRITE_FAILED' if approved and not self.watchdog_stop_sent else 'MANUAL_APPROVAL_REJECTED' if approved else rejection,
            'manual_approval':approval}, allow_nan=False)
        return response

    def ultrasonic_acknowledge(self, request, response):
        if optional(self):
            response.success=False
            response.message=json.dumps({'code':'INDEPENDENT_STOP_NOT_VALIDATED','grants_motion':False})
            return response
        self.refresh_commissioning()
        # Permission to accept NEW commands only; never replay a cached command.
        self.latest_command = (0., 0.)
        self.last_cmd_time = None
        gate = getattr(self, 'commissioning_gate', None)
        response.success = bool((gate is None or gate.motion_authorized)
                                and self.ultrasonic_guard.acknowledge())
        response.message = json.dumps(self.ultrasonic_guard.snapshot(), allow_nan=False)
        return response

    def ultrasonic_stop_timer(self):
        self.command_owner_valid()
        self.refresh_commissioning()
        if getattr(self, '_revocation_stop_pending', False) and self.ser is not None:
            self.watchdog_stop_sent = self.send_command(0., 0.)
        if any(self.latest_command) and not self.motor_interlock_clear():
            self.latest_command = (0., 0.)
            self.last_cmd_time = None
            self.watchdog_stop_sent = self.send_command(0., 0.)
            self.get_logger().error('MANUAL_APPROVAL_OR_TRANSPORT_PENDING' if optional(self) else 'ULTRASONIC STOP: '+self.ultrasonic_guard.snapshot()['reason'])

    def command_owner_valid(self):
        if not getattr(self, 'require_command_arbiter', False):
            return True
        publishers = self.get_publishers_info_by_topic('/cmd_vel')
        valid = (len(publishers) == 1 and publishers[0].node_name == 'totet_command_arbiter'
                 and publishers[0].node_namespace == '/')
        if not valid and not getattr(self, '_command_owner_fault', False):
            lock_transport_motion(self, 'COMMAND_OWNER_INVALID: STOP and fresh operator approval required')
        self._command_owner_fault = not valid
        return valid

    def cmd_vel_callback(self, message):
        if self.command_owner_valid():
            return super().cmd_vel_callback(message)

    def refresh_commissioning(self):
        gate = getattr(self, 'commissioning_gate', None)
        if optional(self):
            if gate is not None:
                if (gate.manual_scope==NAV_SCOPE or gate.manual_profile==WEB_020_PROFILE) and gate.manual_permission() and (gate.navigation_identity or {}).get('map_sha256')!=selected_navigation_map_sha():
                    lock_transport_motion(self,'NAVIGATION_MAP_CHANGED')
                had_permission = gate.motion_authorized
                allowed = gate.manual_permission()
                if had_permission and not allowed:
                    reason='MANUAL_APPROVAL_EXPIRED' if 'expired' in gate.reason.lower() else 'MANUAL_APPROVAL_REVOKED'
                    lock_transport_motion(self, reason)
                elif had_permission and not self.manual_core_healthy():
                    sample=getattr(self,'_commissioning_stationary',None)
                    if not sample:reason='CORE_TELEMETRY_MISSING'
                    elif not 0<=time.monotonic()-sample['at']<=.5:reason='CORE_TELEMETRY_STALE'
                    elif (getattr(self,'_manual_in_motion',False) and self._manual_started_at is not None
                            and sample['at']>self._manual_started_at and sample['safety_stop'] is True):
                        reason='MCU_STOP_DURING_MOTION'
                    else:reason='CORE_TELEMETRY_INVALID'
                    lock_transport_motion(self,reason)
            return
        if gate is None:
            return
        had_permission = gate.commissioned or gate.motion_authorized
        enabled = gate.maintain(self.ultrasonic_guard.snapshot())
        self.ultrasonic_guard.hardware_verified = enabled
        if had_permission and not gate.commissioned:
            lock_transport_motion(self, 'COMMISSIONING_REVOKED: '+gate.reason)
        elif had_permission and not enabled and not self.ultrasonic_guard.latched:
            lock_transport_motion(self, 'MOTION_APPROVAL_REVOKED: '+gate.reason)

    def commissioning_stationary_verified(self):
        sample = getattr(self, '_commissioning_stationary', None)
        return bool(sample and 0 <= time.monotonic()-sample['at'] <= .5
                    and sample['safety_stop'] is True
                    and sample['pwm_left'] == sample['pwm_right'] == 0
                    and abs(sample['rpm_left']) <= .1 and abs(sample['rpm_right']) <= .1
                    and getattr(self, '_stop_confirmation_pending', True) is False)

    def manual_stop_transport_ready(self):
        """Transport-only STOP proof; explicitly NOT proof of physical standstill."""
        sample = getattr(self, '_commissioning_stationary', None)
        now = time.monotonic()
        sent, ack = getattr(self, '_last_stop_sent_mono', None), getattr(self, '_last_stop_ack_mono', None)
        return bool(sample and 0 <= now-sample['at'] <= .5
                    and sample['safety_stop'] is True
                    and sample['pwm_left'] == sample['pwm_right'] == 0
                    and self.manual_core_healthy()
                    and not any(self.latest_command)
                    and getattr(self, 'require_command_arbiter', False)
                    and self.command_owner_valid()
                    and getattr(self, '_stop_confirmation_pending', True) is False
                    and all(type(x) in (int,float) and math.isfinite(x) for x in (sent,ack))
                    and 0 < sent <= ack <= now and now-ack <= 5.)

    def manual_start_ready(self):
        """Signed operator observation AND current STOP; never rewrites encoder stationary."""
        gate = getattr(self, 'commissioning_gate', None)
        return bool(gate and (gate.manual_permission('KEYBOARD') or gate.manual_scope=='WEB_MANUAL_SESSION' and gate.manual_permission('WEB'))
                    and gate.manual_control_mode == MANUAL_OPEN_LOOP
                    and (gate.manual_stationary_observed or gate.manual_scope in ('LOCAL_KEYBOARD','WEB_MANUAL_SESSION'))
                    and not getattr(self, '_open_loop_start_consumed', False)
                    and self.manual_stop_transport_ready())

    def commissioning_apply(self, response, scope, path):
        if optional(self):
            response.success=False
            response.message=json.dumps({'code':'ULTRASONIC_COMMISSIONING_NOT_REQUIRED','grants_motion':False})
            return response
        self.refresh_commissioning()
        if not self.commissioning_stationary_verified():
            response.success = False
            self.commissioning_gate.reason = 'Fresh STOP/PWM/RPM and STOP ACK required before operator-file access'
            response.message = json.dumps(self.commissioning_gate.snapshot(), allow_nan=False)
            return response
        try:
            # A configured but initially absent key may be provisioned later by
            # the operator. Load only on this explicit stationary request.
            if self.commissioning_gate.key is None and self._commissioning_key_path:
                key = read_private_file(self._commissioning_key_path, 32)
                if len(key) != 32:
                    raise ValueError('Operator key must be exactly32bytes')
                self.commissioning_gate.key = key
            approved = self.commissioning_gate.accept(read_token(path), scope=scope,
                stationary=self.commissioning_stationary_verified())
        except (OSError, ValueError, TypeError, RecursionError):
            approved = False
            self.commissioning_gate.reason = 'Missing/invalid private operator approval file'
        response.success = approved
        if approved:
            # Permission never acknowledges a latch, ARMs or replays a command.
            self.latest_command = (0., 0.)
            self.last_cmd_time = None
            self.ultrasonic_guard.latched = True
            self.ultrasonic_guard.clear_since = None
            self._stop_confirmation_pending = True
            self.watchdog_stop_sent = self.send_command(0., 0.)
        response.message = json.dumps(self.commissioning_gate.snapshot(), allow_nan=False)
        return response

    def commissioning_activate(self, request, response):
        return self.commissioning_apply(response, 'ULTRASONIC_COMMISSIONING',
                                        self._commissioning_certificate_path)

    def commissioning_authorize_motion(self, request, response):
        return self.commissioning_apply(response, 'MOTION_TEST', self._motion_certificate_path)

    def commissioning_revoke(self, request, response):
        lock_transport_motion(self, 'OPERATOR_REVOKE')
        self.watchdog_stop_sent = self.send_command(0., 0.)
        response.success = True
        response.message = json.dumps(self.commissioning_gate.snapshot(), allow_nan=False)
        return response

    def set_parameters_callback(self, parameters):
        requested = None
        for parameter in parameters:
            if parameter.name != 'mapping_pwm':
                continue
            if (
                parameter.type_ != Parameter.Type.INTEGER
                or not validate_mapping_pwm(parameter.value)
            ):
                return SetParametersResult(
                    successful=False,
                    reason=(
                        f'mapping_pwm must be an integer from '
                        f'{PWM_MIN_ACTIVE} through {PWM_MAX_MAPPING}'
                    ),
                )
            requested = int(parameter.value)

        if requested is not None:
            if getattr(self, 'commissioning_gate', None) is not None:
                lock_transport_motion(self, 'MAPPING_PWM_CHANGED: new operator review required')
            self.mapping_pwm = requested
            # A runtime limit change is atomic with a hard stop. Motion can
            # resume only after a fresh teleop command using the new ceiling.
            self.latest_command = (0.0, 0.0)
            self.last_cmd_time = None
            self.watchdog_stop_sent = self.send_command(0.0, 0.0)
            self.get_logger().info(
                f'mapping_pwm set to {self.mapping_pwm}; STOP sent'
            )
        return SetParametersResult(successful=True)

    def next_sequence(self):
        sequence = self.tx_sequence
        self.tx_sequence = (self.tx_sequence + 1) & 0xFFFF
        return sequence

    def open_serial(self):
        if self.ser is not None or time.monotonic() < self.next_open_attempt:
            return
        lock_transport_motion(self, 'UART_RECONNECT: fresh evidence and acknowledgement required')
        # Base reconnect cannot replay cached motion after the lock above.
        CmdVelUART.open_serial(self)
        if self.ser is not None:
            self.watchdog_stop_sent = self.send_command(0., 0.)

    def close_serial_after_error(self, operation, error):
        lock_transport_motion(self, 'UART_'+operation.upper()+'_FAILED: '+str(error)[:160])
        CmdVelUART.close_serial_after_error(self, operation, error)

    def check_command_watchdog(self):
        barrier=getattr(self,'_motion_zero_barrier',None)
        if barrier is not None and time.monotonic()-barrier['sent_at']>=MOTION_START_ZERO_TIMEOUT:
            lock_transport_motion(self,'MCU_START_ZERO_HANDSHAKE_TIMEOUT')
        if (optional(self) and getattr(self, '_manual_in_motion', False)
                and (self.last_cmd_time is None or time.monotonic()-self.last_cmd_time >= self.command_timeout)):
            lock_transport_motion(self, 'MANUAL_COMMAND_TIMEOUT')
        if getattr(self, '_stop_confirmation_pending', False):
            now = time.monotonic()
            previous = getattr(self, '_stop_retry_at', None)
            if previous is None or now-previous >= .5:
                # Retry even when a rejected STOP produces no more ERR frames.
                # Keep this rate bound when UART is disconnected or writes fail.
                self._stop_retry_at = now
                self.watchdog_stop_sent = self.send_command(0., 0.)
            return
        CmdVelUART.check_command_watchdog(self)

    def send_command(self, linear, angular):
        if optional(self) and not (linear or angular):
            self._motion_zero_barrier = None
            self._motion_zero_ack_at = None
            # Idle zero is normal teleop, not a new physical-evidence review.
            # Priority STOP revokes ARM/source at the existing MUX/API boundary.
            self.latest_command = (0., 0.)
        self.refresh_commissioning()
        if self.ser is None:
            return False
        # USB overrides the legacy implementation, so its output boundary must
        # enforce the same limits BEFORE fixed-point serialization/frame length.
        linear, angular = float(linear), float(angular)
        gate = getattr(self, 'commissioning_gate', None)
        if (optional(self) and gate and (gate.manual_stage == 'INITIAL_TRIAL'
                or getattr(gate, 'manual_profile', None) in COMMAND_PROFILES)
                and gate.manual_permission() and not gate.manual_velocity_allowed(linear, angular)):
            lock_transport_motion(self, 'INITIAL_TRIAL_VELOCITY_LIMIT')
            linear = angular = 0.
        if not (math.isfinite(linear) and math.isfinite(angular)):
            linear = angular = 0.
        # Only a valid, explicitly signed proposal can expand the legacy boundary.
        forward_cap = .20 if (gate and getattr(gate, 'manual_profile', None) in COMMAND_PROFILES
                              and gate.manual_permission()) else .10
        linear = max(-.08, min(forward_cap, linear))
        angular = max(-.30, min(.30, angular))
        if (linear or angular) and not self.motor_interlock_clear():
            linear = angular = 0.
            self.latest_command = (0., 0.)
            self.last_cmd_time = None
        prime_zero=False
        if (linear or angular) and optional(self) and gate and gate.manual_scope in ('LOCAL_KEYBOARD','WEB_MANUAL_SESSION',NAV_SCOPE) and (gate.manual_control_mode==MANUAL_OPEN_LOOP or gate.manual_scope==NAV_SCOPE) and not getattr(self,'_manual_in_motion',False):
            # A successful serial write is not MCU execution. Do not label a
            # queued idle STOP as a stop of the first nonzero command. Establish
            # zero-command execution first, without suppressing ANY STOP sample.
            barrier=getattr(self,'_motion_zero_barrier',None)
            if barrier is None:
                prime_zero=True
                linear=angular=0.
                self.latest_command=(0.,0.)
                self._motion_zero_ack_at=None
            else:
                now=time.monotonic();sample=getattr(self,'_commissioning_stationary',None) or {}
                ack=getattr(self,'_motion_zero_ack_at',None)
                if now-barrier['sent_at']>=MOTION_START_ZERO_TIMEOUT:
                    lock_transport_motion(self,'MCU_START_ZERO_HANDSHAKE_TIMEOUT')
                    linear=angular=0.
                elif not (ack is not None and sample.get('at',0)>ack>=barrier['sent_at']
                        and sample.get('safety_stop') is False
                        and sample.get('pwm_left')==sample.get('pwm_right')==0
                        and type(sample.get('command_age_ms')) is int
                        and 0<=sample['command_age_ms']<MOTION_START_ZERO_TIMEOUT*1000):
                    self.latest_command=(0.,0.)
                    return True  # Wait in ZERO; no retry storm, no cached nonzero.
                else:
                    trace_motion(self,'ZERO_EXECUTION_CONFIRMED',sample=dict(sample))
                    self._motion_zero_barrier=self._motion_zero_ack_at=None
        sequence = self.next_sequence()
        packet = encode_frame(
            'CMD', sequence,
            (float(linear), float(angular), self.mapping_pwm),
        )
        try:
            written = self.ser.write(packet)
            if written != len(packet):
                raise SerialException(f'Incomplete R1 write: {written}/{len(packet)} bytes')
            if prime_zero or (linear or angular):
                trace_motion(self,'TX',raw=packet.decode('ascii').strip())
            if prime_zero:
                self._motion_zero_barrier={'sequence':sequence,'sent_at':time.monotonic()}
                self.get_logger().info(f'Motion start: ZERO seq={sequence}; waiting for ACK and executed-zero TEL, no nonzero sent')
            if optional(self):
                if (linear or angular) and gate and gate.manual_control_mode == MANUAL_OPEN_LOOP:
                    self._open_loop_start_consumed = True
                if (linear or angular) and not getattr(self, '_manual_in_motion', False):
                    self._manual_started_at = time.monotonic()
                if not (linear or angular):self._manual_started_at = None
                self._manual_in_motion = bool(linear or angular)
            if linear == 0. and angular == 0.:
                self._revocation_stop_pending = False
                self._stop_ack_sequence = sequence
                self._stop_retry_at = time.monotonic()
                self._last_stop_sent_mono = self._stop_retry_at
            self.get_logger().debug(
                f'TX -> ESP32 | {packet.decode("ascii").rstrip()}'
            )
            return True
        except (SerialException, OSError) as error:
            self.close_serial_after_error('write', error)
            return False

    def handle_serial_line(self, line):
        if not line.startswith(chr(36)):
            self.get_logger().debug(
                f'Ignoring non-R1 serial line: {line}'
            )
            return
        try:
            frame = decode_frame(line)
        except ProtocolError as error:
            self.get_logger().warning(f'Ignoring invalid R1 frame: {error}')
            return

        if frame.frame_type in ('TEL','ACK','ERR') and (getattr(self,'_motion_zero_barrier',None) is not None or getattr(self,'_manual_in_motion',False)):
            trace_motion(self,'RX',raw=line)

        if frame.frame_type == 'TEL':
            self.handle_telemetry_frame(frame)
        elif frame.frame_type == 'IMU':
            self.imu_receiver.accept(frame)
        elif frame.frame_type == 'UST':
            try:
                measurements = parse_measurements(frame)
            except ProtocolError as error:
                self.get_logger().warning(f'Ignoring invalid UST: {error}')
                return
            try:
                accepted = self.ultrasonic_guard.update_measurements(measurements)
            except (ValueError, TypeError, AttributeError, RuntimeError):
                if not optional(self):raise
                accepted = False
            if not accepted and not optional(self) and getattr(self, 'commissioning_gate', None) is not None:
                lock_transport_motion(self, 'UST_ORDER_INVALID: commissioning revoked')
            self.ultrasonic_stop_timer()
        elif frame.frame_type == 'ERR':
            detail = ','.join(frame.fields)
            now = time.monotonic()
            previous_stop = self.watchdog_stop_sent
            had_motion = any(self.latest_command)
            last_tx = getattr(self, '_stop_retry_at', None)
            self._esp32_error_count = getattr(self, '_esp32_error_count', 0)+1
            self._esp32_error = detail[:160]
            self._esp32_error_sequence = frame.sequence
            self._esp32_error_at = now
            # seq=0 TOO_LONG cannot be correlated to an accepted command; it
            # still invalidates the wire transaction and must never keep motion.
            lock_transport_motion(self, 'UART_ERR: '+detail[:160])
            # A rejected STOP can otherwise produce an ERR/STOP feedback flood.
            # Always stop fresh motion immediately, then retry at a bounded rate.
            if had_motion or not previous_stop or last_tx is None or now-last_tx >= .5:
                self.watchdog_stop_sent = self.send_command(0., 0.)
            else:
                self.watchdog_stop_sent = previous_stop
            last_log = getattr(self, '_esp32_error_log_at', None)
            if last_log is None or now-last_log >= 2.:
                self.get_logger().warning(
                    f'ESP32 error for seq={frame.sequence}: {detail}; motion latched, STOP only'
                )
                self._esp32_error_log_at = now
        elif frame.frame_type == 'HELLO':
            try:
                self.ultrasonic_diagnostics.accept_hello(frame)
            except (ValueError, TypeError, AttributeError, RuntimeError):
                if not optional(self):raise
            lock_transport_motion(self, 'ESP32_BOOT: commissioning epoch invalidated')
            # A new boot does not prove the same firmware/hardware identity.
            # Recommission with operator evidence; never inherit a prior true flag.
            self.ultrasonic_guard = UltrasonicGuard(
                clock=self.ultrasonic_guard.clock,
                hardware_verified=False)
            self.watchdog_stop_sent = self.send_command(0., 0.)
            self.get_logger().info(
                f'ESP32 hello: {",".join(frame.fields)}'
            )
        elif frame.frame_type == 'ACK':
            barrier=getattr(self,'_motion_zero_barrier',None)
            if barrier is not None and frame.sequence==barrier['sequence']:
                if frame.fields==('OK',):self._motion_zero_ack_at=time.monotonic()
                else:lock_transport_motion(self,'MCU_START_ZERO_ACK_REJECTED')
            if (frame.sequence == getattr(self, '_stop_ack_sequence', None)
                    and frame.fields in (('OK',), ('OUTPUT_DISABLED',))):
                self._last_stop_ack_mono = time.monotonic()
            if (getattr(self, '_stop_confirmation_pending', False)
                    and frame.sequence == getattr(self, '_stop_ack_sequence', None)
                    and frame.fields in (('OK',), ('OUTPUT_DISABLED',))):
                self._stop_confirmation_pending = False
                # Wire acceptance is not commissioning, ARM or latch release.
            self.get_logger().debug(
                f'ESP32 ACK seq={frame.sequence}: {",".join(frame.fields)}'
            )
        else:
            self.get_logger().debug(
                f'Ignoring R1 frame type {frame.frame_type}'
            )

    def handle_telemetry_frame(self, frame):
        try:
            telemetry = parse_telemetry(optional_tel(frame) if optional(self) else frame)
        except ProtocolError as error:
            self.get_logger().warning(f'Ignoring invalid telemetry: {error}')
            return
        numeric_values = (
            telemetry.rpm_left,
            telemetry.rpm_right,
            telemetry.ultrasonic_left_mm,
            telemetry.ultrasonic_center_mm,
            telemetry.ultrasonic_right_mm,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            return
        if getattr(self, 'commissioning_gate', None) is not None:
            self._commissioning_stationary = {
                'at': time.monotonic(), 'rpm_left': telemetry.rpm_left,
                'rpm_right': telemetry.rpm_right, 'pwm_left': telemetry.pwm_left,
                'pwm_right': telemetry.pwm_right, 'safety_stop': telemetry.safety_stop,
                'telemetry_sequence':telemetry.sequence,'uptime_ms':telemetry.uptime_ms,
                'command_age_ms':telemetry.command_age_ms}
        try:
            self.ultrasonic_diagnostics.accept_telemetry(telemetry)
            if not self.ultrasonic_guard.measurement_mode:
                self.ultrasonic_guard.update((telemetry.ultrasonic_left_mm,
                                              telemetry.ultrasonic_center_mm,
                                              telemetry.ultrasonic_right_mm))
            sensor_status = self.ultrasonic_guard.snapshot()
        except (ValueError, TypeError, AttributeError, RuntimeError):
            if not optional(self):raise
            sensor_status = unavailable_snapshot()
        self.ultrasonic_stop_timer()
        self.encoder_left = telemetry.encoder_left
        self.encoder_right = telemetry.encoder_right
        self.left_encoder_publisher.publish(
            Int32(data=telemetry.encoder_left)
        )
        self.right_encoder_publisher.publish(
            Int32(data=telemetry.encoder_right)
        )
        self.left_rpm_publisher.publish(Float32(data=telemetry.rpm_left))
        self.right_rpm_publisher.publish(Float32(data=telemetry.rpm_right))
        self.ultrasonic_left_publisher.publish(
            Float32(data=telemetry.ultrasonic_left_mm)
        )
        self.ultrasonic_center_publisher.publish(
            Float32(data=telemetry.ultrasonic_center_mm)
        )
        self.ultrasonic_right_publisher.publish(
            Float32(data=telemetry.ultrasonic_right_mm)
        )
        for name, channel in sensor_status['channels'].items():
            # -1 remains an invalid sentinel, never a safe/clear distance.
            self.ultrasonic_si_publishers[name].publish(Float32(
                data=channel['distance_m'] if channel['distance_m'] is not None else -1.))
        self.safety_publisher.publish(Bool(data=telemetry.safety_stop))
        if telemetry.pwm_left is not None:
            self.left_pwm_publisher.publish(Int32(data=telemetry.pwm_left))
            self.right_pwm_publisher.publish(Int32(data=telemetry.pwm_right))
            self.applied_mapping_pwm_publisher.publish(
                Int32(data=telemetry.mapping_pwm)
            )
            self.pwm_frequency_publisher.publish(
                Int32(data=telemetry.pwm_frequency_hz)
            )
        self.update_odometry(
            telemetry.encoder_left,
            telemetry.encoder_right,
            telemetry.uptime_ms,
        )


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = CmdVelUSB()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
