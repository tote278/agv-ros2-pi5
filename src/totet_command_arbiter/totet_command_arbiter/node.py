"""Single output ROS arbiter. Launch only during approved migration or isolated tests."""
import json
import time
import uuid
import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor
from geometry_msgs.msg import Twist
from std_msgs.msg import String, Bool
from std_srvs.srv import Trigger
from .core import LeaseMux, finite
from .protocol import (INPUTS, CONTROL, STOP, STATUS, OUTPUT, private_key,
                       decode_control, decode_input, graph_errors)


def manual_trial_metadata(approval):
    """Fixed limits for signed initial trial; no new authority or publisher."""
    if not isinstance(approval, dict):return False, None
    if approval.get('scope')=='NAVIGATION_SUPERVISED':
        limits={'NAV2_EXISTING_V1':{'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30},'NAV2_020_V2':{'linear_m_s':.20,'reverse_m_s':.08,'angular_rad_s':.30}}.get(approval.get('command_profile'))
        valid=(approval.get('operation_mode')=='NAVIGATION_AUTO' and approval.get('control_mode')=='NAVIGATION_SUPERVISED'
            and limits is not None and approval.get('allowed_sources')==['NAV2']
            and approval.get('acceptance_stage')=='NAVIGATION_ACCEPTANCE' and approval.get('odometry_trusted') is True
            and approval.get('limits')==limits and isinstance(approval.get('navigation_session_id'),str)
            and len(approval['navigation_session_id'])==32 and isinstance(approval.get('map_sha256'),str) and len(approval['map_sha256'])==64)
        return bool(valid),limits if valid else None
    if approval.get('scope')=='WEB_MANUAL_SESSION':
        session=approval.get('web_session_id')
        expected={'WEB_MAPPING_010_V1':{'linear_m_s':.10,'reverse_m_s':.03,'angular_rad_s':.15},'WEB_MAPPING_020_V1':{'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.15}}.get(approval.get('command_profile'))
        valid=(approval.get('acceptance_stage')=='WEB_SESSION'
            and approval.get('control_mode')=='MANUAL_OPEN_LOOP'
            and expected is not None
            and approval.get('allowed_sources')==['WEB']
            and approval.get('operator_stationary_observed') is (approval.get('command_profile')=='WEB_MAPPING_020_V1')
            and approval.get('physical_verification')==('SIGNED_OPERATOR_REVIEW' if approval.get('command_profile')=='WEB_MAPPING_020_V1' else 'NOT_ASSERTED_BY_WEB_AUTH')
            and approval.get('odometry_trusted') is False and approval.get('limits')==expected
            and isinstance(session,str) and len(session)==32 and all(c in '0123456789abcdef' for c in session))
        return bool(valid),expected if valid else None
    if approval.get('scope')=='LOCAL_KEYBOARD':
        session=approval.get('local_session_id')
        profiles={'MAPPING_020_V1':{'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.05},
                  'MAPPING_020_V2':{'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.15}}
        expected=profiles.get(approval.get('command_profile'))
        valid=(approval.get('acceptance_stage')=='LOCAL_SESSION'
            and approval.get('control_mode')=='MANUAL_OPEN_LOOP'
            and expected is not None
            and approval.get('allowed_sources')==['KEYBOARD']
            and approval.get('operator_stationary_observed') is False
            and approval.get('physical_verification')=='NOT_ASSERTED_BY_LOCAL_AUTH'
            and approval.get('odometry_trusted') is False and approval.get('limits')==expected
            and isinstance(session,str) and len(session)==32 and all(c in '0123456789abcdef' for c in session))
        return bool(valid),expected if valid else None
    stage = approval.get('acceptance_stage', 'FULL_ACCEPTANCE')
    profile = approval.get('command_profile')
    mode = approval.get('control_mode')
    if mode not in (None, 'MANUAL_OPEN_LOOP'):return False, None
    if mode == 'MANUAL_OPEN_LOOP' and not (
            stage in ('INITIAL_TRIAL','FULL_ACCEPTANCE') and profile == 'MAPPING_020_V1'
            and approval.get('allowed_sources') == ['KEYBOARD']
            and approval.get('operator_stationary_observed') is True
            and approval.get('odometry_trusted') is False):return False, None
    if stage == 'FULL_ACCEPTANCE' and profile is None:return True, None
    limits = approval.get('limits')
    expected = {'linear_m_s': .05, 'angular_rad_s': .05}
    if profile == 'MAPPING_020_V1':
        expected = {'linear_m_s': .20, 'reverse_m_s': .03, 'angular_rad_s': .05}
    valid = ((stage == 'INITIAL_TRIAL' or stage == 'FULL_ACCEPTANCE' and profile == 'MAPPING_020_V1') and approval.get('allowed_sources') == ['KEYBOARD']
             and profile in (None, 'MAPPING_020_V1') and isinstance(limits, dict) and limits == expected)
    return bool(valid), expected if valid else None


class CommandArbiter(Node):
    def __init__(self, **kwargs):
        super().__init__('totet_command_arbiter', **kwargs)
        if self.get_namespace()!='/' or any(self.resolve_topic_name(t)!=t for t in (OUTPUT,CONTROL,STOP,STATUS,*INPUTS.values())):
            raise ValueError('Command interfaces/namespace cannot be remapped; migrate upstream sources')
        self.key=private_key(self.declare_parameter('operator_key_path','',ParameterDescriptor(read_only=True)).value)
        self.mux=LeaseMux(time.monotonic)
        self.guard=None;self.guard_at=0.;self.pending=None;self.sent_at=0.
        self.authority_context=None;self.invalid_messages=0;self.arm_wall=0.
        self.generation=uuid.uuid4().hex
        self.last_output=None;self.output_time=None
        self.output=self.create_publisher(Twist,OUTPUT,1)
        self.status_pub=self.create_publisher(String,STATUS,1)
        self.client=self.create_client(Trigger,'/robot/safety_status')
        self.legacy_client=self.create_client(Trigger,'/ultrasonic/status')
        self.create_subscription(String,CONTROL,self.control,1)
        self.create_subscription(Bool,STOP,self.stop,1)
        for source,topic in INPUTS.items():self.create_subscription(String,topic,self.input_callback(source),1)
        self.create_timer(.05,self.tick)
        self.create_timer(.1,self.observe_guard)

    @staticmethod
    def owner(endpoint):
        ns=endpoint.node_namespace.rstrip('/')
        return ns+'/'+endpoint.node_name if ns else endpoint.node_name

    def graph(self):
        source=self.mux.source or (self.mux.pending[0] if self.mux.pending else None)
        pubs={t:[self.owner(p) for p in self.get_publishers_info_by_topic(t)] for t in (OUTPUT,CONTROL,*([INPUTS[source]] if source else []))}
        subs={OUTPUT:[self.owner(p) for p in self.get_subscriptions_info_by_topic(OUTPUT)]}
        return graph_errors(pubs,subs,source if self.mux.armed or pubs.get(INPUTS.get(source,'')) else None)

    def observe_guard(self):
        if self.pending is not None:
            if time.monotonic()-self.sent_at>.5:self.pending.cancel();self.pending=None
            else:return
        client=self.client if self.client.service_is_ready() else self.legacy_client
        if not client.service_is_ready():return
        f=client.call_async(Trigger.Request());self.pending=f;self.sent_at=time.monotonic()
        def complete(future):
            if future is not self.pending:return
            self.pending=None
            try:
                response=future.result()
                if response.success and len(response.message.encode())<=131072:
                    value=json.loads(response.message,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
                    if isinstance(value,dict):self.guard=value;self.guard_at=time.monotonic()
            except (ValueError,TypeError,AttributeError,RuntimeError,RecursionError):pass
        f.add_done_callback(complete)

    def health(self):
        g=self.guard or {}
        if not isinstance(g,dict):return False,False,None
        comm=g.get('commissioning',{});tx=g.get('stop_transaction',{});boundary=g.get('command_boundary',{})
        if not all(isinstance(v,dict) for v in (comm,tx,boundary)):return False,False,None
        fresh=0<=time.monotonic()-self.guard_at<=.5
        context=g.get('context') or comm.get('context')
        binding_keys=('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')
        context_ok=(isinstance(context,dict)
                    and all(isinstance(context.get(k),str) and context[k].strip() for k in binding_keys)
                    and isinstance(self.authority_context,dict)
                    and all(self.authority_context.get(k)==context[k] for k in binding_keys))
        healthy=bool(fresh and self.key and context_ok and comm.get('commissioned') is True
                     and comm.get('motion_authorized') is True and g.get('hardware_verified') is True
                     and boundary.get('require_arbiter') is True
                     and boundary.get('owner_fault') is False
                     and g.get('latched') is False and g.get('blocked') is False and g.get('measurement_age_verified') is True
                     and not self.graph())
        if g.get('ultrasonic_role')=='OPTIONAL_TELEMETRY':
            approval = g.get('manual_approval') or {}
            mux = getattr(self, 'mux', None)
            source = (mux.source or (mux.pending[0] if mux.pending else None)) if mux else None
            uart = g.get('uart') or {}
            stage_valid, _ = manual_trial_metadata(approval)
            healthy = bool(fresh and self.key and context_ok and isinstance(approval, dict) and stage_valid
                and approval.get('scope') in ('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION')
                and approval.get('operation_mode')=='MAPPING_MANUAL'
                and approval.get('authorized') is True and source in ('WEB', 'KEYBOARD')
                and isinstance(approval.get('allowed_sources'), list)
                and 1 <= len(approval['allowed_sources']) <= 2
                and all(isinstance(x, str) and x in ('WEB', 'KEYBOARD') for x in approval['allowed_sources'])
                and len(set(approval['allowed_sources'])) == len(approval['allowed_sources'])
                and source in approval['allowed_sources'] and g.get('motion_permitted') is True
                and g.get('core_telemetry_fresh') is True
                and boundary.get('require_arbiter') is True and boundary.get('owner_fault') is False
                and isinstance(uart, dict) and uart.get('command_protocol')=='R1'
                and uart.get('stop_confirmation_pending') is False and not self.graph())
            if approval.get('scope')=='WEB_MANUAL_SESSION':
                healthy=bool(healthy and source=='WEB' and isinstance(self.authority_context,dict)
                    and self.authority_context.get('web_session_id')==approval.get('web_session_id')
                    and (approval.get('command_profile')!='WEB_MAPPING_020_V1' or all(self.authority_context.get(k)==approval.get(k) for k in ('client_sha256','map_sha256'))))
            if approval.get('scope')=='NAVIGATION_SUPERVISED':
                healthy=bool(fresh and self.key and context_ok and stage_valid and source=='NAV2'
                    and approval.get('authorized') is True and g.get('motion_permitted') is True
                    and g.get('core_telemetry_fresh') is True and boundary.get('require_arbiter') is True
                    and boundary.get('owner_fault') is False and uart.get('command_protocol')=='R1'
                    and uart.get('stop_confirmation_pending') is False and not self.graph()
                    and all(self.authority_context.get(k)==approval.get(k) for k in
                            ('navigation_session_id','client_sha256','map_sha256')))
            if approval.get('scope')=='LOCAL_KEYBOARD':
                healthy=bool(healthy and source=='KEYBOARD' and isinstance(self.authority_context,dict)
                    and self.authority_context.get('local_session_id')==approval.get('local_session_id'))
        start_proof = bool(fresh and tx.get('stationary_verified') is True)
        if g.get('ultrasonic_role') == 'OPTIONAL_TELEMETRY' and isinstance(g.get('manual_approval'),dict) and g['manual_approval'].get('control_mode') == 'MANUAL_OPEN_LOOP':
            start_proof = bool(healthy and tx.get('manual_start_ready') is True)
        if g.get('ultrasonic_role')=='OPTIONAL_TELEMETRY' and (g.get('manual_approval') or {}).get('scope')=='NAVIGATION_SUPERVISED':
            start_proof=bool(healthy and tx.get('navigation_start_ready') is True)
        return healthy, start_proof, tx.get('last_stop_ack_mono') if fresh else None

    def zero(self):
        self.output.publish(Twist());self.last_output=(0.,0.);self.output_time=time.monotonic()

    def revoke(self,reason):
        self.mux.stop(reason);self.authority_context=None
        self.generation=uuid.uuid4().hex;self.zero()

    def stop(self,message):
        if message.data is True:self.revoke('Priority STOP')

    def control(self,message):
        d=decode_control(message.data,self.key,time.time())
        if d is None or d['generation']!=self.generation:
            self.invalid_messages=min(2**31-1,self.invalid_messages+1)
            return
        if self.graph():self.revoke('Command graph ownership invalid');return
        if d['action']=='select':
            if d['armed'] is not False:return  # Source changes disarm before requesting a lease.
            if self.mux.select(d['source'],d['lease_id'],d['sequence']):
                self.authority_context=d['context'];self.zero()
        else:
            identity=self.mux.pending if self.mux.phase=='SWITCHING' else (self.mux.source,self.mux.lease_id)
            if identity!=(d['source'],d['lease_id']) or d['sequence']<=self.mux.control_seq:return
            old=self.authority_context or {};current=d['context']
            transport=('host_boot_id','source_sha256','connection_epoch_nonce')
            if any(old.get(k)!=current.get(k) for k in transport):
                self.revoke('Transport context changed; select source again');return
            disarmed_renew=not self.mux.armed and d['armed'] is False
            if not disarmed_renew and current!=old:
                if self.mux.armed and d['armed'] is False:self.revoke('ARM withdrawn')
                return
            was_armed=self.mux.armed
            accepted=self.mux.renew(d['source'],d['lease_id'],d['sequence'],armed=d['armed'])
            # A disarmed source lease can follow changing sensor approval epochs.
            # Transport/generation stays bound; armed safety context cannot be rebound.
            if accepted and disarmed_renew and self.mux.phase!='STOPPED':self.authority_context=current
            if not was_armed and self.mux.armed:self.arm_wall=time.time()
            if self.mux.phase=='STOPPED':self.revoke(self.mux.reason)

    def input_callback(self,source):
        def receive(message):
            d=decode_input(message.data,time.time())
            if d is None or d['source']!=source:
                if self.mux.source==source:self.revoke('Invalid selected command')
                self.invalid_messages=min(2**31-1,self.invalid_messages+1);return
            healthy,stationary,ack=self.health()
            phase=self.mux.phase
            self.mux.tick(healthy=healthy,stationary=stationary,stop_ack_at=ack)
            sent=time.monotonic()-(time.time()-d['issued_at'])
            accepted=self.mux.ingest(source,d['lease_id'],d['sequence'],sent,d['linear'],d['angular'])
            # Explicit owner ZERO must reach the current Bridge even if output
            # is already zero: the next NEW input can request a fresh STOP ACK.
            if accepted and source=='WEB' and d['linear']==d['angular']==0.:self.zero()
            if phase!='STOPPED' and self.mux.phase=='STOPPED':self.revoke(self.mux.reason)
        return receive

    def tick(self):
        healthy,stationary,ack=self.health()
        if self.graph() and self.mux.phase!='STOPPED':self.revoke('Command graph ownership invalid')
        phase=self.mux.phase
        linear,angular=self.mux.tick(healthy=healthy,stationary=stationary,stop_ack_at=ack)
        g = self.guard if isinstance(self.guard, dict) else {}
        _, limits = manual_trial_metadata(g.get('manual_approval'))
        # Global decoder supports the proposal, but legacy approval never expands.
        limits = limits or {'linear_m_s': .10, 'reverse_m_s': .08, 'angular_rad_s': .30}
        if (not -limits.get('reverse_m_s',limits['linear_m_s']) <= linear <= limits['linear_m_s']
                or abs(angular)>limits['angular_rad_s']):
            self.mux.stop('INITIAL_TRIAL_VELOCITY_LIMIT')
            linear = angular = 0.
        if phase!='STOPPED' and self.mux.phase=='STOPPED':self.revoke(self.mux.reason)
        message=Twist();message.linear.x=linear;message.angular.z=angular
        # Zero once at each stop/switch; repeated CMD(0,0) resets the MCU watchdog
        # and masks its STOP flag. Node/status stay alive; nonzero keeps 20Hz cadence.
        desired=(linear,angular)
        if linear or angular or self.last_output!=desired:
            self.output.publish(message);self.last_output=desired;self.output_time=time.monotonic()
        s=self.mux.snapshot();s.update(healthy=healthy,guard_age_sec=max(0.,time.monotonic()-self.guard_at),
                                     graph_errors=self.graph(),key_available=self.key is not None,
                                     last_output=list(self.last_output) if self.last_output is not None else None,
                                     output_age_sec=time.monotonic()-self.output_time if self.output_time is not None else None,
                                     invalid_messages=self.invalid_messages,generation=self.generation,armed_at_unix=self.arm_wall,issued_at=time.time())
        if g.get('ultrasonic_role') == 'OPTIONAL_TELEMETRY':
            approval=g.get('manual_approval')
            if not isinstance(approval,dict):approval={}
            valid_metadata,_=manual_trial_metadata(approval)
            authorized=(valid_metadata and approval.get('authorized') is True and approval.get('scope') in ('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION','NAVIGATION_SUPERVISED'))
            s.update(command_profile=approval.get('command_profile') if authorized else None,
                     control_mode=approval.get('control_mode') if authorized else None,
                     odometry_trusted=approval.get('odometry_trusted'),
                     acceptance_stage=approval.get('acceptance_stage') if authorized else None,
                     motion_authorized=authorized,
                     command_limits={'linear_m_s':limits['linear_m_s'],
                                     'reverse_m_s':limits.get('reverse_m_s',limits['linear_m_s']),
                                     'angular_rad_s':limits['angular_rad_s']} if authorized else
                                     {'linear_m_s':0.,'reverse_m_s':0.,'angular_rad_s':0.})
        self.status_pub.publish(String(data=json.dumps(s,allow_nan=False)))


def main(args=None):
    rclpy.init(args=args);node=CommandArbiter()
    try:rclpy.spin(node)
    finally:
        node.mux.stop('Shutdown');node.zero();node.destroy_node();rclpy.shutdown()
