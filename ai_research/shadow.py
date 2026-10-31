"""OPTIONAL future ROS diagnostic observer. Not deployed by research training.

Only two allowed publishers below, both /ai/... String diagnostics. No Action,
services, serial, velocity, Goal, InitialPose, ARM or parameter modification.
"""
import argparse
import json
import math
from .inference import RiskInference


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--model-run',required=True)
    p.add_argument('--operator-approved-shadow',action='store_true')
    args=p.parse_args()
    if not args.operator_approved_shadow:
        p.error('Live node is NOT authorized by offline research: explicit operator approval required')
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.time import Time
    from sensor_msgs.msg import LaserScan
    from std_msgs.msg import String
    from tf2_ros import Buffer,TransformListener

    class Shadow(Node):
        def __init__(self):
            super().__init__('totet_ai_shadow',namespace='/ai')
            self.engine=RiskInference(args.model_run)
            self.buffer=Buffer()
            self.listener=TransformListener(self.buffer,self)
            self.pub=self.create_publisher(String,'/ai/totet/risk',10)
            self.subscription=self.create_subscription(LaserScan,'/scan',self.scan,qos_profile_sensor_data)
            self.last_receive=None
            self.last_process=None
            self.create_timer(.2,self.watchdog)

        def emit(self,result):
            message=String()
            message.data=json.dumps(result,allow_nan=False)
            self.pub.publish(message)

        def scan(self,msg):
            import time
            now=time.monotonic()
            self.last_receive=now
            if self.last_process is not None and now-self.last_process<.1:
                return  # Throttle display only; never alter the ROS scan stream.
            self.last_process=now
            stamp=Time.from_msg(msg.header.stamp)
            age=(self.get_clock().now().nanoseconds-stamp.nanoseconds)/1e9
            if stamp.nanoseconds<=0:
                self.emit(self.engine.unknown('INVALID_ROS_TIMESTAMP'));return
            try:
                t=self.buffer.lookup_transform('base_link',msg.header.frame_id,stamp)
                q=t.transform.rotation
                xyz=t.transform.translation
                if abs(q.x)>1e-3 or abs(q.y)>1e-3 or abs(xyz.x)>1e-3 or abs(xyz.y)>1e-3:
                    raise ValueError('Non-planar/non-centered extrinsic unsupported by this model')
                yaw=math.atan2(2*q.w*q.z,1-2*q.z*q.z)
            except Exception as e:
                self.emit(self.engine.unknown('TF_UNAVAILABLE_OR_UNSUPPORTED: '+str(e)));return
            result=self.engine.scan(msg.ranges,msg.angle_min,msg.angle_increment,
                                    msg.range_min,msg.range_max,yaw,age)
            result['scan_frame']=msg.header.frame_id
            result['scan_stamp_ns']=stamp.nanoseconds
            self.emit(result)

        def watchdog(self):
            import time
            if self.last_receive is None or time.monotonic()-self.last_receive>.5:
                self.emit(self.engine.unknown('NO_FRESH_SCAN'))

    rclpy.init()
    node=Shadow()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__=='__main__':
    main()
