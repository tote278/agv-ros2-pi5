"""SYNTHETIC_TEST_ONLY responsiveness probe, no production graph/model/control."""
import json,math,time,resource,os
from pathlib import Path
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.executors import SingleThreadedExecutor
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry
from geometry_msgs.msg import TransformStamped
from totet_hybrid_ai.node import HybridNode
from totet_hybrid_ai.interfaces import ALLOWED
ctx=rclpy.context.Context();ctx.init(args=[],domain_id=181);assert ctx.get_domain_id()==181
node=HybridNode(context=ctx,parameter_overrides=[rclpy.parameter.Parameter('dashboard_port',value=0),rclpy.parameter.Parameter('provenance',value='SYNTHETIC_TEST_ONLY')])
fixture=Node('phase2_responsiveness_fixture',context=ctx);executor=SingleThreadedExecutor(context=ctx);executor.add_node(node);executor.add_node(fixture)
scanpub=fixture.create_publisher(LaserScan,'/scan',qos_profile_sensor_data);odompub=fixture.create_publisher(Odometry,'/odom',qos_profile_sensor_data)
t=TransformStamped();t.header.frame_id='base_link';t.child_frame_id='laser';t.transform.rotation.z=1.;node.tf_buffer.set_transform_static(t,'SYNTHETIC_FIXTURE')
tick=[];pulse=[];original=node.tick;last=[None]
def measured_tick():
 begin=time.perf_counter();original();tick.append((time.perf_counter()-begin)*1000)
node.tick_timer.callback=measured_tick
rr=[1.]*8192
for i in range(0,len(rr),19):rr[i]=float('inf')
active=[False]
def produce():
 if not active[0]:return
 stamp=fixture.get_clock().now().to_msg();s=LaserScan();s.header.stamp=stamp;s.header.frame_id='laser';s.angle_min=-math.pi;s.angle_increment=2*math.pi/8192;s.range_min=.05;s.range_max=16.;s.ranges=rr
 o=Odometry();o.header.stamp=stamp;o.header.frame_id='odom';o.child_frame_id='base_link';o.pose.pose.orientation.w=1.;scanpub.publish(s);odompub.publish(o)
def heartbeat():
 now=time.monotonic()
 if last[0] is not None:pulse.append((now-last[0])*1000)
 last[0]=now
fixture.create_timer(.02,produce);fixture.create_timer(.02,heartbeat)
started=time.monotonic();cpu=resource.getrusage(resource.RUSAGE_SELF);snapshots=[]
try:
 while time.monotonic()-started<5:
  elapsed=time.monotonic()-started;active[0]=1<=elapsed<4
  executor.spin_once(timeout_sec=.01)
  snapshots.append((elapsed,node.snapshot()['state']))
 assert any(state=='MODEL_BLOCKED' for elapsed,state in snapshots if 2<elapsed<4)
 assert snapshots[-1][1]=='WAITING_FOR_SENSORS'
 assert {p.topic_name for p in node.publishers}==set(ALLOWED)
 assert all(fixture.count_publishers(t)==0 for t in ('/cmd_vel','/cmd_vel_nav','/arm','/goal_pose','/initialpose'))
 current=resource.getrusage(resource.RUSAGE_SELF);end=time.monotonic()-started
 def percent(v):return {f'p{q}_ms':float(np.percentile(v,q)) for q in (50,95,99)}
 report={'provenance':'SYNTHETIC_TEST_ONLY','domain_id':181,'beam_count':8192,'fixture_publish_hz':50,'inference_models':0,'artifact_inference':'NOT_TESTED_NO_ACCEPTED_PRETRAINED_MODEL','elapsed_sec':end,'tick_complete':percent(tick),'tick_max_ms':max(tick),'heartbeat_intervals':percent(pulse),'heartbeat_deadline_ms':20,'input_replaced':node.store.replaced,'history_len':len(node.history),'max_history_len':300,'state_transitions':sorted(set(state for _,state in snapshots)),'final_state':snapshots[-1][1],'parent_peak_rss_mib':current.ru_maxrss/1024,'parent_cpu_sec':(current.ru_utime+current.ru_stime)-(cpu.ru_utime+cpu.ru_stime),'ai_publisher_count':len(list(node.publishers)),'control_publishers':0,'real_time_certificate':False,'Nav2_under_load':'NOT_TESTED'}
 Path('logs/hybrid_ai_phase2_20261014/ros_responsiveness.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
finally:
 node.destroy_node();fixture.destroy_node();executor.shutdown();ctx.shutdown()
