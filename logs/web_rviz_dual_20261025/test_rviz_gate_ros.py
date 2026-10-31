"""Actual candidate callback and ROS topics, domain181 only. Fake authority, no motor."""
import os,time
from types import SimpleNamespace as NS
import pytest
import rclpy
from rclpy.context import Context
from rclpy.node import Node
from rclpy.executors import SingleThreadedExecutor
from geometry_msgs.msg import PoseStamped,PoseWithCovarianceStamped
import agv_mobile_api as api
from test_dual import rig


def test_ros_rviz_click_mode_ownership_duplicate_stop_and_no_auto_replay(rig):
 assert os.environ.get('ROS_DOMAIN_ID')=='181' and os.environ.get('ROS_AUTOMATIC_DISCOVERY_RANGE')=='LOCALHOST'
 c,r,s,m,f=rig;ctx=Context();rclpy.init(context=ctx,domain_id=181)
 node=Node('agv_mobile_api',context=ctx);bt=Node('bt_navigator',context=ctx);rviz=Node('rviz',context=ctx)
 b=object.__new__(api.RosBridge);b.node=node;b.command_mux=NS(snapshot=lambda:dict(m));b.snapshot=lambda:dict(s);b.rviz_proposals=r.rviz_proposals;b.rviz_proposal_context=lambda:{'epoch':r.command_epoch};b.logger=NS(info=lambda *a:None)
 node.create_publisher(PoseWithCovarianceStamped,'/initialpose',10)
 b.rviz_admitted_publisher=node.create_publisher(PoseStamped,'/navigation/rviz_goal_admitted',10);b.rviz_goal_admission=r.admit_rviz_goal
 received=[];bt.create_subscription(PoseStamped,'/navigation/rviz_goal_admitted',lambda v:received.append(v),10);node.create_subscription(PoseStamped,'/goal_pose',b._rviz_goal_callback,10);pub=rviz.create_publisher(PoseStamped,'/goal_pose',10)
 r.bridge=b;r.arm_owner='MOCK_ONLY';r.arm_connection='conn';r.arm_epoch=r.command_epoch;r.stop_requested=False;r.control_connections={'conn':{'token':'MOCK_ONLY','ping':time.monotonic()}};r.operator_commands_enabled=lambda _:True;r.operator_owner_valid=lambda _:True;r.connection_live=lambda _:True
 f['armed']=True;m['armed_at_unix']=time.time()-1
 ex=SingleThreadedExecutor(context=ctx)
 for n in [node,bt,rviz]:ex.add_node(n)
 def spin(seconds=.2):
  end=time.monotonic()+seconds
  while time.monotonic()<end:ex.spin_once(timeout_sec=.01)
 def pose(x):
  p=PoseStamped();p.header.frame_id='map';p.header.stamp=rviz.get_clock().now().to_msg();p.pose.position.x=x;p.pose.orientation.w=1.;return p
 try:
  spin(.8);assert b.rviz_goal_gated()
  msg=pose(.1);pub.publish(msg);spin();assert not received and not f['action_calls'] # WEB owns
  r.web_manual['navigation_client']='RVIZ';msg=pose(.2);pub.publish(msg);spin();assert len(received)==1
  pub.publish(msg);spin();assert len(received)==1 # repeatedDDSsample not secondGoal
  msg2=pose(.3);pub.publish(msg2);spin();assert len(received)==2 # native BT may preempt this in realNav2
  r.stop_requested=True;pub.publish(pose(.4));spin();assert len(received)==2
  r.stop_requested=False;spin();assert len(received)==2 # no automatic replay
  r.web_manual['expires']=time.monotonic()-1;pub.publish(pose(.5));spin();assert len(received)==2
  assert not f['action_calls'] # existing callback forwards once, never sends secondActionGoal
 finally:
  for n in [node,bt,rviz]:ex.remove_node(n);n.destroy_node()
  ex.shutdown();ctx.shutdown()
