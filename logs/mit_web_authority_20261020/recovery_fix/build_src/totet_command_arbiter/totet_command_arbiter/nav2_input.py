"""Nav2 velocity adapter only: no Goal/ARM/output publisher or lease acquisition."""
import time
import rclpy
from rclpy.node import Node
from rcl_interfaces.msg import ParameterDescriptor
from geometry_msgs.msg import Twist, TwistStamped
from std_msgs.msg import String
from .client import LeaseInput
from .protocol import INPUTS,STATUS
from .core import finite


class Nav2Input(Node):
    def __init__(self,**kwargs):
        super().__init__('totet_nav2_command_input',**kwargs)
        if self.get_namespace()!='/' or any(self.resolve_topic_name(t)!=t for t in (INPUTS['NAV2'],STATUS,'/command/nav2_raw')):
            raise ValueError('Nav2 input interfaces cannot be remapped')
        self.publisher=self.create_publisher(String,INPUTS['NAV2'],1)
        self.client=LeaseInput('NAV2',lambda raw:self.publisher.publish(String(data=raw)))
        self.create_subscription(String,STATUS,lambda msg:self.client.update(msg.data),1)
        stamped=self.declare_parameter('stamped',False,ParameterDescriptor(read_only=True)).value
        self.create_subscription(TwistStamped if stamped else Twist,'/command/nav2_raw',self.velocity,1)

    def velocity(self,message,info):
        endpoints=self.get_publishers_info_by_topic('/command/nav2_raw')
        if len(endpoints)!=1 or endpoints[0].node_name!='velocity_smoother' or endpoints[0].node_namespace!='/':return
        if isinstance(message,TwistStamped):
            stamp=message.header.stamp.sec+message.header.stamp.nanosec*1e-9;message=message.twist
        else:
            raw=info.get('source_timestamp') if isinstance(info,dict) else getattr(info,'source_timestamp',None)
            if not finite(raw) or raw<=0:return
            stamp=raw*1e-9
        if not -.05<=time.time()-stamp<=.25:return
        if any(not finite(v) or v!=0. for v in (message.linear.y,message.linear.z,message.angular.x,message.angular.y)):return
        self.client.send(message.linear.x,message.angular.z,stamp)


def main(args=None):
    rclpy.init(args=args);node=Nav2Input()
    try:rclpy.spin(node)
    finally:node.destroy_node();rclpy.shutdown()
