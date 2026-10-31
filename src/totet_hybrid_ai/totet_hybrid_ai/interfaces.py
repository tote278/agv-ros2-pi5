"""Resolved-name/type publisher gate. No control publisher can be created."""
import json
import math
from rclpy.node import Node
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue

ALLOWED = {f'/ai/{name}': 'diagnostic_msgs/msg/DiagnosticArray' for name in
    ('status','sensor_health','model_health','dl/risk','rl/proposal','supervisor','metrics')}
ALLOWED['/ai/visualization_marker']='visualization_msgs/msg/MarkerArray'


def type_name(typ):
    return typ.__module__.split('.')[0]+'/msg/'+typ.__name__


def validate_publisher(topic, typ):
    if ALLOWED.get(topic)!=typ:raise ValueError('SHADOW_PUBLISHER_REJECTED: '+topic+' '+typ)


class _SilentParameterEvents:
    """ROS declarations need a sink; observer never publishes parameter events."""
    def publish(self, event):pass


class GuardedNode(Node):
    def __init__(self,name,**kwargs):
        self._bootstrap_events=True
        super().__init__(name,namespace='/ai',enable_rosout=False,start_parameter_services=False,**kwargs)
        self._bootstrap_events=False

    def create_publisher(self,msg_type,topic,qos_profile,**kwargs):
        resolved=self.resolve_topic_name(topic)
        if self._bootstrap_events and msg_type.__name__=='ParameterEvent':
            if resolved!='/parameter_events':raise ValueError('REMAPPED_PARAMETER_EVENT_REJECTED')
            return _SilentParameterEvents()
        validate_publisher(resolved,type_name(msg_type))
        return super().create_publisher(msg_type,topic,qos_profile,**kwargs)

    def create_client(self,srv_type,srv_name,**kwargs):
        if srv_type.__name__!='Trigger' or self.resolve_service_name(srv_name)!='/ultrasonic/status':
            raise ValueError('SHADOW_CLIENT_REJECTED')
        return super().create_client(srv_type,srv_name,**kwargs)


def diagnostic(name,values,stamp_sec):
    msg=DiagnosticArray()
    if math.isfinite(stamp_sec) and stamp_sec>=0:
        msg.header.stamp.sec=int(stamp_sec);msg.header.stamp.nanosec=int((stamp_sec-int(stamp_sec))*1e9)
    msg.header.frame_id='base_link'
    s=DiagnosticStatus();s.name='totet_hybrid_ai/'+name;s.hardware_id='SHADOW_ONLY'
    state=str(values.get('state',''))
    s.level=(DiagnosticStatus.OK if state in ('READY_SHADOW','FRESH') or values.get('valid') is True else
        DiagnosticStatus.WARN if state in ('DEGRADED','WARNING') else DiagnosticStatus.ERROR)
    s.message=state or str(values.get('reason','DIAGNOSTIC'))
    def value(v):
        if v is None:return 'unavailable'
        if isinstance(v,bool):return 'true' if v else 'false'
        if isinstance(v,(dict,list,tuple)):return json.dumps(v,ensure_ascii=False,allow_nan=False)[:12000]
        return str(v)[:1000]
    s.values=[KeyValue(key=str(k),value=value(v)) for k,v in values.items()]
    msg.status=[s];return msg
