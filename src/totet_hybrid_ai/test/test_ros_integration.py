"""Actual DDS fixtures are restricted to domain181; never production domain7."""
import importlib
import importlib.util
import math
import time
import pytest


def test_isolated_missing_sensor_graph_tf_and_no_commands():
    assert importlib.util.find_spec('totet_hybrid_ai.node'), 'ROS observer missing'
    from totet_hybrid_ai.node import HybridNode
    import rclpy
    from rclpy.node import Node
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan,Imu
    from nav_msgs.msg import Odometry
    from geometry_msgs.msg import TransformStamped
    from diagnostic_msgs.msg import DiagnosticArray
    from tf2_ros import StaticTransformBroadcaster
    from totet_hybrid_ai.interfaces import ALLOWED
    ctx=rclpy.context.Context();ctx.init(args=[],domain_id=181)
    assert ctx.get_domain_id()==181
    node=HybridNode(context=ctx,parameter_overrides=[rclpy.parameter.Parameter('dashboard_port',value=0),rclpy.parameter.Parameter('provenance',value='SYNTHETIC_TEST_ONLY')])
    fixture=Node('hybrid_fixture_only',context=ctx);ex=SingleThreadedExecutor(context=ctx)
    ex.add_node(node);ex.add_node(fixture)
    messages=[];fixture.create_subscription(DiagnosticArray,'/ai/status',messages.append,10)
    def until(predicate,seconds=4):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            ex.spin_once(timeout_sec=.02)
            if predicate():return
        raise AssertionError(node.snapshot())
    try:
        until(lambda:node.snapshot()['state']=='WAITING_FOR_SENSORS' and messages)
        assert node.snapshot()['provenance']=='SYNTHETIC_TEST_ONLY'
        pscan=fixture.create_publisher(LaserScan,'/scan',qos_profile_sensor_data)
        podom=fixture.create_publisher(Odometry,'/odom',qos_profile_sensor_data)
        b=StaticTransformBroadcaster(fixture)
        t=TransformStamped();t.header.frame_id='base_link';t.child_frame_id='laser'
        t.transform.rotation.x=math.sqrt(.5);t.transform.rotation.w=math.sqrt(.5);b.sendTransform(t)
        def publish(valid=True,future=False):
            stamp=fixture.get_clock().now().to_msg()
            scan=LaserScan();scan.header.stamp=stamp;
            if future:scan.header.stamp.sec+=5
            scan.header.frame_id='laser';scan.angle_min=-math.pi
            scan.angle_increment=math.pi/180;scan.range_min=.05;scan.range_max=8.;scan.ranges=[1.]*360
            odom=Odometry();odom.header.stamp=stamp;odom.header.frame_id='odom';odom.child_frame_id='base_link' if valid else 'wrong'
            odom.pose.pose.orientation.w=1.;pscan.publish(scan);podom.publish(odom)
        timer=fixture.create_timer(.05,publish)
        until(lambda:node.snapshot()['state']=='WAITING_FOR_TF')
        t.transform.rotation.x=0.;t.transform.rotation.z=1.;t.transform.rotation.w=0.;b.sendTransform(t)
        until(lambda:node.snapshot()['state']=='MODEL_BLOCKED')
        assert node.snapshot()['geometry']['provenance']=='ALGORITHMIC_BASELINE'
        assert node.snapshot()['models']['dl']['valid'] is False
        fixture.destroy_timer(timer)
        until(lambda:node.snapshot()['state']=='WAITING_FOR_SENSORS')
        timer=fixture.create_timer(.05,lambda:publish(False))
        until(lambda:node.snapshot()['sensors']['odom']['state']=='INVALID')
        fixture.destroy_timer(timer)
        timer=fixture.create_timer(.05,lambda:publish(True,True))
        until(lambda:node.snapshot()['sensors']['scan']['state']=='INVALID')
        assert not node.snapshot()['motion_permission']
        pubs={p.topic_name for p in node.publishers}
        assert pubs==set(ALLOWED)
        graph=dict(fixture.get_topic_names_and_types())
        assert all(fixture.count_publishers(t)==0 for t in ('/cmd_vel','/cmd_vel_nav','/goal_pose','/initialpose','/arm'))
        assert not list(node.clients) or all(c.srv_name=='/ultrasonic/status' for c in node.clients)
        assert not node.snapshot()['disagreement']['valid']
    finally:
        node.destroy_node();fixture.destroy_node();ex.shutdown();ctx.shutdown()
