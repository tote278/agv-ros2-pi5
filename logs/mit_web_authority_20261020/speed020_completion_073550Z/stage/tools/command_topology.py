"""Passive migration preflight. Graph + fresh driver/arbiter evidence, no control."""
import json
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src/totet_command_arbiter'))
from totet_command_arbiter.protocol import INPUTS,CONTROL,STATUS,OUTPUT,OWNERS,bounded,graph_errors


def owner(endpoint):
    ns=endpoint.node_namespace.rstrip('/')
    return ns+'/'+endpoint.node_name if ns else endpoint.node_name


def assess(publishers,subscribers,status,status_age,driver,driver_age,nonzero, *, allow_armed_nav_idle=False):
    errors=graph_errors(publishers,subscribers)
    for source,topic in INPUTS.items():
        if publishers.get(topic,[]) not in ([],[OWNERS[source]]):errors.append(source+': unexpected/duplicate input owner')
        if subscribers.get(topic)!=['totet_command_arbiter']:errors.append(source+': missing/duplicate arbiter subscription')
    if not isinstance(status,dict) or not 0<=status_age<=.3:errors.append('Arbiter status missing/stale')
    else:
        evidence=driver if isinstance(driver,dict) else {}
        a=evidence.get('manual_approval') or {};tx=evidence.get('stop_transaction') or {}
        armed_nav_idle=bool(allow_armed_nav_idle and status.get('armed') is True and status.get('phase')=='SELECTED'
            and status.get('active_source')=='NAV2' and status.get('healthy') is True
            and status.get('motion_authorized') is True and status.get('command_profile') in ('NAV2_EXISTING_V1','NAV2_020_V2')
            and status.get('last_output')==[0.,0.] and a.get('scope')=='NAVIGATION_SUPERVISED'
            and a.get('authorized') is True and a.get('allowed_sources')==['NAV2'] and a.get('odometry_trusted') is True
            and driver.get('core_telemetry_fresh') is True and driver.get('motion_permitted') is True
            and (driver.get('uart') or {}).get('stop_confirmation_pending') is False
            and tx.get('stationary_verified') is True)
        if (status.get('armed') is not False and not armed_nav_idle) or status.get('phase') not in ('IDLE','STOPPED','SELECTED'):
            errors.append('Idle check requires disarmed, or explicitly validated armed NAV2 at ZERO')
    if not isinstance(driver,dict) or not 0<=driver_age<=.5:errors.append('Bridge status missing/stale')
    elif driver.get('command_boundary',{}).get('require_arbiter') is not True or driver.get('command_boundary',{}).get('owner_fault') is not False:errors.append('Bridge command boundary not enforced/owner fault')
    if nonzero:errors.append('Nonzero command observed in stationary preflight')
    return errors


class CommandMonitor:
    def __init__(self,node):
        from std_msgs.msg import String
        from geometry_msgs.msg import Twist
        from std_srvs.srv import Trigger
        self.node=node;self.status=self.driver=None;self.status_at=self.driver_at=0.
        self.nonzero=False;self.pending=None;self.sent=0.;self.Trigger=Trigger
        self.client=node.create_client(Trigger,'/robot/safety_status')
        self.legacy_client=node.create_client(Trigger,'/ultrasonic/status')
        node.create_subscription(String,STATUS,self.receive,1)
        node.create_subscription(Twist,OUTPUT,self.command,1)
        node.create_timer(.1,self.poll)

    def receive(self,msg):
        value=bounded(msg.data)
        if isinstance(value,dict):self.status=value;self.status_at=time.monotonic()

    def command(self,msg):
        import math
        self.nonzero |= any(not math.isfinite(v) or abs(v)>1e-9 for v in (msg.linear.x,msg.linear.y,msg.linear.z,msg.angular.x,msg.angular.y,msg.angular.z))

    def poll(self):
        if self.pending is not None:
            if time.monotonic()-self.sent>.5:self.pending.cancel();self.pending=None
            else:return
        client=self.client if self.client.service_is_ready() else self.legacy_client
        if not client.service_is_ready():return
        f=client.call_async(self.Trigger.Request());self.pending=f;self.sent=time.monotonic()
        def done(f):
            if f is not self.pending:return
            self.pending=None
            try:
                r=f.result()
                if r.success and len(r.message)<=131072:
                    value=json.loads(r.message,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
                    if isinstance(value,dict):self.driver=value;self.driver_at=time.monotonic()
            except (ValueError,TypeError,AttributeError,RuntimeError,RecursionError):pass
        f.add_done_callback(done)

    def errors(self, *, allow_armed_nav_idle=False):
        pubs={t:[owner(p) for p in self.node.get_publishers_info_by_topic(t)] for t in (OUTPUT,CONTROL,*INPUTS.values())}
        subs={t:[owner(p) for p in self.node.get_subscriptions_info_by_topic(t)] for t in (OUTPUT,*INPUTS.values())}
        now=time.monotonic()
        return assess(pubs,subs,self.status,now-self.status_at,self.driver,now-self.driver_at,self.nonzero,allow_armed_nav_idle=allow_armed_nav_idle)
