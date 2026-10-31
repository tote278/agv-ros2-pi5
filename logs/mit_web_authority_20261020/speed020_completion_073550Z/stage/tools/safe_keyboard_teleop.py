#!/usr/bin/env python3
"""Lease-based keyboard teleop. No key = STOP; no watchdog changes.

Keyboard has no key-up events: OS repeat renews a 250 ms lease. The first
keypress may expire before OS repeat begins. Hold the key; k/space stop.
"""
import argparse
import math
import os
from pathlib import Path
import select
import sys
import termios
import time
import tty

import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from geometry_msgs.msg import Twist
from std_msgs.msg import Int32, String, Bool

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src/totet_command_arbiter"))
from totet_command_arbiter.client import LeaseInput
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'mobile_app/backend'))
from command_mux_client import LocalKeyboardClient
from rcl_interfaces.msg import Log


KEYS = {'i': (1, 0), ',': (-1, 0), 'j': (0, 1), 'l': (0, -1),
        'u': (1, 1), 'o': (1, -1), 'm': (-1, -1), '.': (-1, 1)}


def describe_health_issue(issue):
    return f'{issue[0]}: {issue[1]}' if issue else 'HEALTHY'


def discard_stalled_input(fd, elapsed, timeout=.25):
    """TTY bytes lack arrival timestamps: discard backlog after a stalled reader."""
    if elapsed>=timeout:
        termios.tcflush(fd,termios.TCIFLUSH)
        return True
    return False


def local_auth_message(reply):
    """One concise state transition, never a raw receipt/service JSON dump."""
    phase=reply.get('grant_phase')
    if phase=='FAILED':
        code=reply.get('reason_code') or 'AUTH_BLOCKED'
        reason=str(reply.get('grant_error') or 'Reopen teleop after resolving the safety condition')
        if reason.lstrip().startswith('{'):reason='Bridge rejected authorization; inspect API safety status'
        return 'AUTH: '+code+' — '+reason.replace('\n',' ')[:180]
    if phase=='WAIT_ARM_STOP':return 'AUTH: PENDING — waiting for fresh STOP ACK; no command replay'
    if phase=='PAUSED':return 'AUTH: PAUSED — STOPPED / WAIT_INPUT; new drive input required'
    if phase in ('READY','READY_ARM'):return 'AUTH: READY — local profile accepted; KEYBOARD lease/safety required before ARM'
    return 'AUTH: PENDING — '+str(phase or 'session handshake')


def control_status(state):
    """Display only: an installed profile is not a signed motion grant."""
    profile = state.get('command_profile') or state.get('acceptance_stage') or 'NOT_GRANTED'
    if not state:
        return profile, 'COMMAND_STATUS_UNAVAILABLE'
    if state.get('motion_authorized') is False:
        return profile, 'MANUAL_APPROVAL_PENDING'
    if state.get('phase') != 'SELECTED' or state.get('active_source') != 'KEYBOARD':
        return profile, 'KEYBOARD_LEASE_PENDING'
    if state.get('armed') is not True:
        return profile, 'ARM_REQUIRED'
    if state.get('healthy') is not True:
        return profile, 'MUX_NOT_HEALTHY'
    return profile, 'READY'


class KeyLease:
    def __init__(self, linear=0.10, angular=0.30, timeout=0.25, reverse=None, adjustable=False):
        self.linear, self.angular, self.timeout = linear, angular, timeout
        self.reverse = min(linear, .08) if reverse is None else reverse
        self.adjustable = adjustable
        self.selected_linear = min(.20, linear) if adjustable else linear
        self.key, self.deadline = '', 0.0

    def reset(self, reset_speed=False):
        self.key, self.deadline = '', 0.0
        if reset_speed:self.selected_linear = min(.20,self.linear) if self.adjustable else self.linear

    def press(self, key, now, forward_limit=None):
        if self.adjustable and key in ('+','=','w','-','x'):
            cap=self.linear if forward_limit is None else min(self.linear,max(0.,forward_limit))
            step=.02 if key in ('+','=','w') else -.02
            self.selected_linear=round(max(0.,min(cap,self.selected_linear+step)),8)
            self.key,self.deadline='',0.0
            return
        if self.adjustable and key in ('k',' '):
            self.reset();return
        if self.adjustable and key not in KEYS:
            self.reset();return
        self.key = key if key in KEYS else ''
        self.deadline = now+self.timeout if self.key else 0.0

    def command(self, now, healthy=True, limits=None):
        if not healthy or self.key and now >= self.deadline:
            self.reset()
        x, z = KEYS.get(self.key, (0, 0))
        forward,reverse,angular=self.selected_linear,self.reverse,self.angular
        if limits is not None:
            forward=min(forward,limits['linear_m_s']);reverse=min(reverse,limits['reverse_m_s']);angular=min(angular,limits['angular_rad_s'])
        return (reverse*x if x<0 else x*forward,z*angular)


class Keyboard(Node):
    def __init__(self, topic, timeout, require_bridge):
        super().__init__('agv_safe_keyboard')
        self.topic = topic
        self.require_bridge = require_bridge
        self.publisher = self.create_publisher(String if require_bridge else Twist, topic, 1)
        self.priority_stop = self.create_publisher(Bool, '/command/stop', 1) if require_bridge else None
        self.lease_input = LeaseInput('KEYBOARD',lambda raw:self.publisher.publish(String(data=raw)))
        if require_bridge:self.create_subscription(String,'/command/status',lambda msg:self.lease_input.update(msg.data),1)
        self.last_encoder = {'left': 0.0, 'right': 0.0}
        self.fault = None
        self.control_fault = None
        for side in ('left', 'right'):
            self.create_subscription(Int32, f'/encoder_{side}_raw',
                lambda msg, s=side: self.seen(s), 20)
        self.create_subscription(Log, '/rosout', self.log, 50)

    def seen(self, side):
        self.last_encoder[side] = time.monotonic()

    def log(self, msg):
        if msg.name == 'cmd_vel_usb' and ('Encoder counter discontinuity detected' in msg.msg
                or 'UART write error' in msg.msg or 'UART read error' in msg.msg):
            self.fault = msg.msg
            if 'UART write error' in msg.msg or 'UART read error' in msg.msg:
                self.control_fault = msg.msg

    def open_loop_selected(self):
        state = getattr(self.lease_input, 'state', {})
        if state.get('control_mode') != 'MANUAL_OPEN_LOOP':return False
        owners = self.get_publishers_info_by_topic('/command/status')
        return bool(len(owners)==1 and owners[0].node_name=='totet_command_arbiter'
                    and owners[0].node_namespace=='/' and self.lease_input.selected()
                    and state.get('control_mode')=='MANUAL_OPEN_LOOP'
                    and state.get('command_profile') in ('MAPPING_020_V1','MAPPING_020_V2')
                    and state.get('motion_authorized') is True
                    and self.lease_input.bounds()=={'linear_m_s':.20,'reverse_m_s':.03,
                        'angular_rad_s':.05 if state.get('command_profile')=='MAPPING_020_V1' else .15})

    def health_issue(self):
        """Explain the existing fail-closed checks; never infer permission from health."""
        publishers = self.count_publishers(self.topic)
        if publishers != 1:
            return 'KEYBOARD_PUBLISHER_COUNT', f'{self.topic}: expected 1, found {publishers}'
        if not self.require_bridge:
            return None
        endpoints = self.get_subscriptions_info_by_topic(self.topic)
        owners=self.get_publishers_info_by_topic('/cmd_vel')
        if len(owners)!=1 or owners[0].node_name!='totet_command_arbiter' or owners[0].node_namespace!='/':
            return 'CMD_VEL_OWNER_MISMATCH', f'expected sole /totet_command_arbiter, found {[(e.node_namespace,e.node_name) for e in owners]}'
        if self.lease_input.seen is None:
            return 'COMMAND_STATUS_UNAVAILABLE', '/command/status not received or rejected timestamp/schema; check MUX/DDS'
        age = time.monotonic()-self.lease_input.seen
        if not 0<=age<=.3:
            return 'COMMAND_STATUS_STALE', f'/command/status age={age:.3f}s; limit=0.300s'
        status_owners=self.get_publishers_info_by_topic('/command/status')
        if (len(status_owners)!=1 or status_owners[0].node_name!='totet_command_arbiter'
                or status_owners[0].node_namespace!='/'):
            return 'COMMAND_STATUS_OWNER_MISMATCH', 'expected sole /totet_command_arbiter status publisher'
        if len([e for e in endpoints if e.node_name == 'totet_command_arbiter' and e.node_namespace=='/']) != 1:
            return 'MUX_SUBSCRIPTION_MISSING', f'{self.topic}: expected one /totet_command_arbiter subscription'
        open_loop = Keyboard.open_loop_selected(self)
        fault = getattr(self, 'control_fault', None) or self.fault
        diagnostic_only = bool(open_loop and fault and 'Encoder counter discontinuity detected' in fault)
        state = self.lease_input.state
        # Opening a disarmed terminal is not motion admission. Keep encoder
        # evidence, but report the missing grant rather than blaming the driver.
        waiting = bool(state.get('armed') is False and (
            state.get('motion_authorized') is False or (
                state.get('motion_authorized') is True
                and state.get('control_mode') == 'MANUAL_OPEN_LOOP'
                and state.get('command_profile') in ('MAPPING_020_V1','MAPPING_020_V2')
                and not self.lease_input.selected())))
        encoder_pending = bool(waiting and not getattr(self, 'control_fault', None)
                               and fault and 'Encoder counter discontinuity detected' in fault)
        if fault and not diagnostic_only and not encoder_pending:
            code = ('ENCODER_FAULT_LATCHED' if 'Encoder counter discontinuity detected' in fault
                    else 'UART_WRITE_FAULT_LATCHED' if 'UART write error' in fault
                    else 'UART_READ_FAULT_LATCHED' if 'UART read error' in fault
                    else 'BRIDGE_FAULT_LATCHED')
            return code, fault
        # Approval identifies the diagnostic policy; MUX safety is an independent
        # motion gate. A transport/STOP failure must never be named encoder fault.
        if open_loop and state.get('healthy') is not True:
            return 'MANUAL_SAFETY_NOT_READY', str(state.get('reason') or 'MUX safety gate not healthy')[:240]
        ages = {side: time.monotonic()-stamp for side,stamp in self.last_encoder.items()}
        if not open_loop and not all(age < .4 for age in ages.values()):
            return 'CORE_INPUT_STALE', f'Bridge input callback ages={ages}; limit=0.400s'
        if encoder_pending:
            code = ('MANUAL_APPROVAL_PENDING' if state.get('motion_authorized') is False
                    else 'KEYBOARD_LEASE_PENDING')
            return code, 'nonzero blocked; encoder diagnostic retained: '+fault
        return None

    def healthy(self):
        return self.health_issue() is None

    def stop(self):
        if self.priority_stop:self.priority_stop.publish(Bool(data=True))

    def send(self, linear, angular):
        if self.require_bridge:return self.lease_input.send(float(linear),float(angular))
        msg = Twist()
        msg.linear.x, msg.angular.z = float(linear), float(angular)
        self.publisher.publish(msg)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--linear', type=float, default=0.10)
    parser.add_argument('--angular', type=float, default=0.30)
    parser.add_argument('--reverse', type=float, default=None,
                        help='reverse <=0.08; forward>0.10 defaults to0.03')
    parser.add_argument('--topic', default='/command/input/keyboard')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--isolated-test', action='store_true', help='only allowed on /diagnostics/ topics')
    args = parser.parse_args()
    if args.self_test:
        lease = KeyLease()
        lease.press('i', 1.0)
        assert lease.command(1.1) == (0.1, 0.0)
        assert lease.command(1.25) == (0.0, 0.0)
        lease.press('j', 2.0)
        assert lease.command(2.1) == (0.0, 0.3)
        assert lease.command(2.11, healthy=False) == (0.0, 0.0)
        assert lease.command(2.12) == (0.0, 0.0)
        lease.press(',', 3)
        assert lease.command(3.1) == (-0.08, 0.0)
        lease.press(' ', 3.11)
        assert lease.command(3.12) == (0.0, 0.0)
        print('KEY_LEASE/STOP/FAULT_NO_RESUME: PASS')
        return
    if not (math.isfinite(args.linear) and 0 < args.linear <= .20
            and math.isfinite(args.angular) and 0 < args.angular <= .30
            and (args.reverse is None or math.isfinite(args.reverse) and 0 < args.reverse <= .08)):
        parser.error('limits: forward <=0.20 m/s; reverse <=0.08 m/s; angular <=0.30 rad/s; signed policy may be stricter')
    if not args.isolated_test and args.topic!='/command/input/keyboard':
        parser.error('Keyboard publishes only its private input; /cmd_vel is forbidden')
    if args.isolated_test and not args.topic.startswith('/diagnostics/'):
        parser.error('--isolated-test requires /diagnostics/ topic; real /cmd_vel forbidden')
    if not sys.stdin.isatty():
        parser.error('requires foreground terminal (tmux window 10)')
    # Python handles Ctrl+C so the context stays usable until finally publishes
    # STOP and releases the API owner; rclpy's default SIGINT shuts it too early.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = Keyboard(args.topic, .25, not args.isolated_test)
    reverse = args.reverse if args.reverse is not None else .03 if args.linear > .10 else None
    lease = KeyLease(args.linear, args.angular, reverse=reverse, adjustable=True)
    local = None
    old = termios.tcgetattr(sys.stdin)
    try:
        # No input is read until discovery and telemetry are healthy.
        deadline = time.monotonic()+5
        pending_codes = ('MANUAL_APPROVAL_PENDING', 'KEYBOARD_LEASE_PENDING')
        while time.monotonic()<deadline:
            rclpy.spin_once(node, timeout_sec=.05)
            issue = node.health_issue()
            if issue is None or issue[0] in pending_codes:break
        issue = node.health_issue()
        if issue is not None and issue[0] not in pending_codes:
            print(f'TELEOP REFUSED: {describe_health_issue(issue)}', flush=True)
            return
        if issue is not None:
            print(describe_health_issue(issue),flush=True)
        if node.require_bridge:
            local=LocalKeyboardClient()
            opened=local.open()
            print('LOCAL_KEYBOARD: xác thực terminal/key, chọn nguồn và heartbeat tự động; output vẫn ZERO.',flush=True)
            if opened.get('blocker'):print('LOCAL BLOCKED: '+opened['blocker']+'; chưa có quyền chuyển động.',flush=True)
        print(f'SAFE TELEOP {args.topic}: linear={lease.selected_linear:.2f}/{args.linear:.2f} m/s angular={args.angular:.2f} rad/s', flush=True)
        print('HOLD i / , / j / l. Space or k: STOP. Ctrl-C: STOP and exit. Lease=250ms; rate=20Hz.', flush=True)
        print('+/= or w: +0.02 m/s; - or x: -0.02 m/s. Starts0.20 (clamped by signed profile); STOP=ZERO.',flush=True)
        print('Phím di chuyển yêu cầu ARM qua API khi signed approval/safety hợp lệ; không cần a/Web/PIN.',flush=True)
        print('Odometry UNTRUSTED. STOP/deadman: ZERO/WAIT_INPUT; fault không tự retry.',flush=True)
        tty.setcbreak(sys.stdin.fileno())
        last_authority=None;last_auth_notice=None
        last_display=None;display_at=0.;was_motion_ready=False
        arm_pending_until=None;waiting_input=False;last_drive_at=None
        def pause_input(reason, *, priority=True):
            nonlocal was_motion_ready,arm_pending_until,waiting_input
            lease.reset();node.send(0,0)
            if priority:node.stop()
            # Keep only the bounded authenticated terminal. A new input must
            # re-establish STOP/lease/start proof; never replay the expired key.
            # Initial zero-only authorization may finish in the background;
            # stopping before it is granted must not be called a revoked grant.
            if priority and local and local.last.get('grant_phase') not in ('WAIT_STOP','WAIT_ACCEPT'):
                local.request('pause')
            was_motion_ready=False;arm_pending_until=None;waiting_input=True
            print('\n'+reason+'; ZERO; STOPPED / WAIT_INPUT. No old input replay.',flush=True)
        def pause_expired_input():
            if local and lease.key and time.monotonic()>=lease.deadline:
                gap_ms=(time.monotonic()-(lease.deadline-lease.timeout))*1000
                pause_input(f'DEADMAN: input_gap={gap_ms:.1f}ms (limit250ms; release vs missing TTY repeat UNKNOWN)',priority=False)
                return True
            return False
        next_publish = time.monotonic();last_input_poll=next_publish
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0)
            pause_expired_input()
            now=time.monotonic()
            discard_stalled_input(sys.stdin.fileno(),now-last_input_poll,lease.timeout)
            last_input_poll=now
            if local:local.tick()
            if local:
                notice=local_auth_message(local.last)
                if notice!=last_auth_notice:print('\n'+notice,flush=True);last_auth_notice=notice
                if local.last.get('grant_phase')=='FAILED':
                    lease.reset();node.stop();break
            state=node.lease_input.state
            authority=tuple(state.get(k) for k in ('lease_id','armed_at_unix','active_source','generation','armed','phase'))
            if authority!=last_authority:lease.reset();last_authority=authority
            motion_ready=node.lease_input.selected() and state.get('armed') is True and state.get('healthy') is True
            if node.require_bridge:motion_ready=motion_ready and state.get('motion_authorized') is True
            if local:
                # Authority validity and input validity are separate. A normal
                # key timeout emits ZERO but does not revoke a healthy source.
                # The cleared KeyLease, not a cached drive byte, gates output.
                motion_ready=motion_ready and local.last.get('armed') is True
            if was_motion_ready and not motion_ready:
                lease.reset();node.stop()
                print('\nTELEOP STOP: '+str(state.get('reason') or 'motion authority lost')[:180]+
                    '; phase='+str(state.get('phase'))+'; authorized='+str(state.get('motion_authorized'))+
                    '; healthy='+str(state.get('healthy'))+'; no automatic retry.',flush=True);break
            was_motion_ready=motion_ready
            if arm_pending_until is not None:
                if motion_ready:
                    arm_pending_until=None
                    # Input queued while ARM was pending is not a new drive
                    # event after confirmation. Do not replay that backlog.
                    termios.tcflush(sys.stdin.fileno(),termios.TCIFLUSH)
                elif time.monotonic()>=arm_pending_until:
                    node.stop();print('\nTELEOP STOP: ARM_STATUS_TIMEOUT; no automatic ARM retry.',flush=True);break
            limits=node.lease_input.bounds() if node.require_bridge else {'linear_m_s':args.linear,'reverse_m_s':lease.reverse,'angular_rad_s':args.angular}
            if node.require_bridge and 'command_limits' not in state:
                # Older runtime cannot advertise signed bounds; never infer .20.
                limits={k:min(v,limits[k]) for k,v in {'linear_m_s':.03,'reverse_m_s':.03,'angular_rad_s':.05}.items()}
            now=time.monotonic()
            wait=min(.05,next_publish-now)
            if lease.key:wait=min(wait,lease.deadline-now)
            ready, _, _ = select.select([sys.stdin], [], [],max(0.0,wait))
            # Expire first; a newly readable byte is a NEW input, not a reason
            # to flush that direction/repeat and force an authorization cycle.
            pause_expired_input()
            if ready:
                # TextIOWrapper.read can prefetch repeated bytes while select()
                # sees an empty kernel fd. Read exactly one unbuffered TTY byte.
                raw_key=os.read(sys.stdin.fileno(),1)
                key=chr(raw_key[0]) if raw_key else ''
                if not key or key == '\x03':
                    break
                if key in (' ','k'):
                    lease.reset(reset_speed=True)
                    pause_input('STOP')
                    continue
                if key in KEYS:
                    read_at=time.monotonic()
                    if waiting_input and last_drive_at is not None:
                        print(f'\nINPUT: new drive byte; read_gap={(read_at-last_drive_at)*1000:.1f}ms (TTY receive timing only)',flush=True)
                    last_drive_at=read_at
                if key in KEYS and local and not motion_ready:
                    lease.reset()
                    if arm_pending_until is not None:continue
                    phase=local.last.get('grant_phase')
                    if (phase not in ('READY','READY_ARM','PAUSED')
                            or phase!='PAUSED' and (not node.lease_input.selected()
                            or state.get('healthy') is not True or state.get('motion_authorized') is not True)):
                        continue
                    # This request exists only because of this actual key event.
                    # It carries intent/identity, never fabricated physical checks.
                    prepared=local.request('prepare')
                    if prepared.get('grant_phase')!='READY_ARM':
                        continue
                    accepted=local.request('arm')
                    if accepted.get('armed') is not True:raise ValueError('ARM_NOT_ACCEPTED')
                    arm_pending_until=time.monotonic()+1.
                    waiting_input=False
                    print('\nARM request accepted; giữ phím để gửi input mới sau ACK. Không replay phím cũ.',flush=True)
                    continue
                lease.press(key, time.monotonic(), forward_limit=limits['linear_m_s'] if node.lease_input.selected() else args.linear)
                if key in KEYS:waiting_input=False
            if time.monotonic() < next_publish:
                continue
            next_publish = time.monotonic()+.05
            issue = node.health_issue()
            healthy = issue is None
            node.send(*lease.command(time.monotonic(), healthy and (motion_ready or not node.require_bridge), limits))
            stop_label='ZERO' if state.get('last_output')==[0.,0.] else 'NONZERO' if isinstance(state.get('last_output'),list) else 'UNKNOWN'
            profile,pending = control_status(state)
            if waiting_input:pending='STOPPED / WAIT_INPUT'
            mode=state.get('control_mode') or 'ENCODER_REQUIRED'
            odometry='UNTRUSTED' if state.get('odometry_trusted') is False else 'NOT_VERIFIED'
            display=(lease.selected_linear,limits['linear_m_s'],state.get('armed'),state.get('phase'),profile,pending,stop_label,mode,odometry)
            if display!=last_display and time.monotonic()-display_at>=.25:
                print(f'\rV={lease.selected_linear:.2f}/{args.linear:.2f} grant={limits["linear_m_s"]:.2f} W={args.angular:.2f} ARM={bool(state.get("armed"))} lease={state.get("phase","UNKNOWN")} profile={profile} STOP={stop_label} wait={pending} mode={mode} odom={odometry}   ',end='',flush=True)
                last_display=display;display_at=time.monotonic()
            if not healthy and issue[0] not in pending_codes:
                print(f'\nTELEOP STOP: {describe_health_issue(issue)}', flush=True)
                break
    except (ValueError, OSError) as error:
        print('\nTELEOP STOP: '+str(error),flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        print(flush=True)
        if local:
            try:local.close()
            except (ValueError,OSError):pass  # Lease expires fail-closed if API is gone.
        if rclpy.ok():node.stop()
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
        # Repeated STOP for one second, not a single exit packet.
        deadline = time.monotonic()+1.0
        while rclpy.ok() and time.monotonic()<deadline:
            node.send(0, 0)
            rclpy.spin_once(node, timeout_sec=.05)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
