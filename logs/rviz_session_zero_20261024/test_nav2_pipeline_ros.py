"""Real ROS executor/adapter/MUX in domain181, fake safety/Bridge. NO motors/Goal."""
import os,time,json
import pytest
import rclpy
from rclpy.context import Context
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.executors import SingleThreadedExecutor
from geometry_msgs.msg import Twist
from std_msgs.msg import String,Bool
from std_srvs.srv import Trigger
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.nav2_input import Nav2Input
from totet_command_arbiter.protocol import CONTROL,STOP,OUTPUT,sign_control

def test_real_nav2_adapter_zero_idle_5s_next_motion_then_stop(tmp_path):
 assert os.environ.get('ROS_DOMAIN_ID')=='181'
 assert os.environ.get('ROS_AUTOMATIC_DISCOVERY_RANGE')=='LOCALHOST'
 ctx=Context();rclpy.init(context=ctx,domain_id=181);assert ctx.get_domain_id()==181
 key=tmp_path/'TEST_ONLY.key';key.write_bytes(b'T'*32);key.chmod(0o600)
 mux=CommandArbiter(context=ctx,parameter_overrides=[Parameter('operator_key_path',value=str(key))]);adapter=Nav2Input(context=ctx)
 api=Node('agv_mobile_api',context=ctx);bridge=Node('cmd_vel_usb',context=ctx);smoother=Node('velocity_smoother',context=ctx)
 pub=api.create_publisher(String,CONTROL,1);stop=api.create_publisher(Bool,STOP,1);raw=smoother.create_publisher(Twist,'/command/nav2_raw',1)
 state={'ack':None,'outputs':[]}
 bridge.create_subscription(Twist,OUTPUT,lambda m:(state['outputs'].append((time.monotonic(),m.linear.x,m.angular.z)),state.update(ack=time.monotonic()) if m.linear.x==m.angular.z==0 else None),1)
 identity={'host_boot_id':'TEST_ONLY','source_sha256':'c'*64,'epoch_nonce':'a'*32,'connection_epoch_nonce':'b'*32,'navigation_session_id':'e'*32,'client_sha256':'f'*64,'map_sha256':'d'*64}
 approval=dict(scope='NAVIGATION_SUPERVISED',authorized=True,operation_mode='NAVIGATION_AUTO',control_mode='NAVIGATION_SUPERVISED',command_profile='NAV2_EXISTING_V1',allowed_sources=['NAV2'],acceptance_stage='NAVIGATION_ACCEPTANCE',odometry_trusted=True,limits={'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30},**{k:identity[k] for k in ('navigation_session_id','client_sha256','map_sha256')})
 def health(req,res):
  res.success=True;res.message=json.dumps({'ultrasonic_role':'OPTIONAL_TELEMETRY','context':identity,'manual_approval':approval,'motion_permitted':True,'core_telemetry_fresh':True,'command_boundary':{'require_arbiter':True,'owner_fault':False},'uart':{'command_protocol':'R1','stop_confirmation_pending':False},'stop_transaction':{'navigation_start_ready':True,'stationary_verified':True,'last_stop_ack_mono':state['ack']}});return res
 bridge.create_service(Trigger,'/ultrasonic/status',health)
 ex=SingleThreadedExecutor(context=ctx);nodes=[mux,adapter,api,bridge,smoother]
 for n in nodes:ex.add_node(n)
 lease='9'*32;sequence=0;last_renew=0.
 def renew(action='renew',armed=True):
  nonlocal sequence,last_renew
  sequence+=1;last_renew=time.monotonic()
  pub.publish(String(data=sign_control(dict(version=1,action=action,source='NAV2',lease_id=lease,sequence=sequence,issued_at=time.time(),armed=armed,context=identity,generation=mux.generation),b'T'*32)))
 def run(seconds,velocity=None,renewals=True):
  end=time.monotonic()+seconds;last_input=0.
  while time.monotonic()<end:
   now=time.monotonic()
   if renewals and now-last_renew>.08:renew()
   if velocity is not None and now-last_input>.05:
    msg=Twist();msg.linear.x,msg.angular.z=velocity;raw.publish(msg);last_input=now
   ex.spin_once(timeout_sec=.005)
 try:
  run(.5,renewals=False);assert not mux.graph()
  renew('select',False);run(.15,renewals=False);renew(armed=False);run(.15,renewals=False)
  assert mux.mux.phase=='SELECTED'
  renew(armed=True);run(.15)
  assert mux.mux.armed and mux.mux.healthy
  run(.3,(.1,0.));assert any(x==.1 for _,x,w in state['outputs'])
  run(.2,(0.,0.));cut=time.monotonic();run(5.) # NO velocity input during real5s gap
  assert mux.mux.phase=='SELECTED' and mux.mux.lease_id==lease and mux.mux.armed
  assert all(x==w==0 for at,x,w in state['outputs'] if at>=cut)
  run(.3,(0.,.2));assert any(at>cut and w==.2 for at,x,w in state['outputs'])
  stop.publish(Bool(data=True));run(.1,renewals=False)
  assert mux.mux.phase=='STOPPED' and not mux.mux.armed
  run(.1,(.1,0.),renewals=False)
  assert state['outputs'][-1][1:]==(0.,0.)
 finally:
  for n in nodes:ex.remove_node(n);n.destroy_node()
  ex.shutdown();ctx.shutdown()
