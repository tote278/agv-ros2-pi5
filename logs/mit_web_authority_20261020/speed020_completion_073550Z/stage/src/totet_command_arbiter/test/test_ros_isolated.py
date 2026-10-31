"""SYNTHETIC_TEST_ONLY: local domain 181, fake guard, no serial or real motors."""
import json
import os
import time
import pytest
import rclpy
from rclpy.context import Context
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.executors import SingleThreadedExecutor
from std_msgs.msg import String,Bool
from geometry_msgs.msg import Twist
from std_srvs.srv import Trigger
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.protocol import CONTROL,STATUS,STOP,OUTPUT,INPUTS,sign_control,input_message


@pytest.fixture
def rig(tmp_path):
    assert os.environ.get('ROS_DOMAIN_ID')=='181'
    assert os.environ.get('ROS_AUTOMATIC_DISCOVERY_RANGE')=='LOCALHOST'
    ctx=Context();rclpy.init(context=ctx,domain_id=181)
    assert ctx.get_domain_id()==181
    key=tmp_path/'SYNTHETIC_TEST_ONLY.key';key.write_bytes(b'T'*32);key.chmod(0o600)
    arb=CommandArbiter(context=ctx,parameter_overrides=[Parameter('operator_key_path',value=str(key))])
    api=Node('agv_mobile_api',context=ctx);bridge=Node('cmd_vel_usb',context=ctx)
    control=api.create_publisher(String,CONTROL,1);inp=api.create_publisher(String,INPUTS['WEB'],1)
    stop=api.create_publisher(Bool,STOP,1)
    state={'status':{},'outputs':[],'ack':None,'authorized':False,'require':True}
    context={'host_boot_id':'SYNTHETIC_TEST_ONLY','source_sha256':'c'*64,
             'epoch_nonce':'a'*32,'connection_epoch_nonce':'b'*32}
    def output(msg):
        state['outputs'].append((time.monotonic(),msg.linear.x,msg.angular.z))
        if msg.linear.x==msg.angular.z==0.:state['ack']=time.monotonic()
    bridge.create_subscription(Twist,OUTPUT,output,1)
    api.create_subscription(String,STATUS,lambda msg:state.update(status=json.loads(msg.data)),1)
    def health(_req,response):
        response.success=True
        response.message=json.dumps({'data_mode':'SYNTHETIC_TEST_ONLY',
            'commissioning':{'context':context,'commissioned':state['authorized'],'motion_authorized':state['authorized']},
            'hardware_verified':state['authorized'],'latched':not state['authorized'],'blocked':not state['authorized'],
            'measurement_age_verified':True,'command_boundary':{'require_arbiter':state['require'],'owner_fault':False},
            'stop_transaction':{'stationary_verified':True,'last_stop_ack_mono':state['ack']}})
        return response
    bridge.create_service(Trigger,'/ultrasonic/status',health)
    executor=SingleThreadedExecutor(context=ctx)
    for n in (arb,api,bridge):executor.add_node(n)
    def spin(predicate,seconds=2.):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            executor.spin_once(timeout_sec=.01)
            if predicate():return
        assert predicate(),state
    spin(lambda:state['status'].get('generation') and not arb.graph())
    seq=[0];lease='d'*32
    def authority(action='renew',armed=False):
        seq[0]+=1
        payload=dict(version=1,action=action,source='WEB',lease_id=lease,sequence=seq[0],
                     issued_at=time.time(),armed=armed,context=context,generation=state['status']['generation'])
        control.publish(String(data=sign_control(payload,b'T'*32)))
    yield arb,api,bridge,state,spin,authority,inp,stop,lease
    for n in (arb,api,bridge):executor.remove_node(n);n.destroy_node()
    executor.shutdown();ctx.shutdown()


def test_real_executor_refuses_without_commissioning_and_never_replays_after_stop(rig):
    arb,api,bridge,state,spin,authority,inp,stop,lease=rig
    authority('select');spin(lambda:state['status'].get('phase')=='SELECTED')
    authority(armed=True)
    inp.publish(String(data=input_message('WEB',lease,1,.1,.3,time.time())))
    spin(lambda:state['status'].get('phase')=='STOPPED')
    assert all(x==w==0. for _,x,w in state['outputs'])
    stop.publish(Bool(data=True));spin(lambda:state['status'].get('phase')=='STOPPED')


def test_real_executor_bounded_test_input_stop_and_owner_loss(rig):
    arb,api,bridge,state,spin,authority,inp,stop,lease=rig
    state['authorized']=True
    authority('select');spin(lambda:state['status'].get('phase')=='SELECTED')
    authority(armed=True);spin(lambda:state['status'].get('armed') and state['status'].get('healthy'))
    inp.publish(String(data=input_message('WEB',lease,1,.1,.3,time.time())))
    spin(lambda:any(x==.1 and w==.3 for _,x,w in state['outputs']))
    old_generation=state['status']['generation'];stop.publish(Bool(data=True))
    spin(lambda:state['status'].get('phase')=='STOPPED' and state['status']['generation']!=old_generation)
    stamp=time.monotonic();authority(armed=True)
    inp.publish(String(data=input_message('WEB',lease,2,.1,.3,time.time())))
    # Idle zero is not a heartbeat: pump callbacks rather than require repeated zero.
    spin(lambda:time.monotonic()-stamp>=.15)
    assert arb.mux.phase=='STOPPED' and arb.last_output==(0.,0.)
    assert all(x==w==0. for t,x,w in state['outputs'] if t>stamp)
    rogue=api.create_publisher(Twist,OUTPUT,1)
    spin(lambda:bool(arb.graph()))
    assert arb.mux.tick(healthy=False)==(0.,0.)
    api.destroy_publisher(rogue)


def test_real_node_rejects_output_remapping_without_touching_robot():
    assert os.environ.get('ROS_DOMAIN_ID')=='181'
    ctx=Context();rclpy.init(context=ctx,domain_id=181)
    try:
        with pytest.raises(ValueError,match='cannot be remapped'):
            CommandArbiter(context=ctx,cli_args=['--ros-args','-r','/cmd_vel:=/unsafe'])
    finally:ctx.shutdown()
