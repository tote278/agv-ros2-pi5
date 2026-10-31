"""SYNTHETIC_TEST_ONLY, isolated domain181, only zero Twist output.
Models the measured delay between last CMD(0,0) and firmware STOP evidence.
"""
import json,os,time,uuid
import rclpy
from rclpy.node import Node
from rclpy.context import Context
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from std_msgs.msg import String,Bool
from geometry_msgs.msg import Twist
from std_srvs.srv import Trigger
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.protocol import sign_control, input_message


def test_disarmed_sources_survive_rotating_approval_epoch_without_motion(tmp_path):
    assert os.environ['ROS_DOMAIN_ID']=='181'
    ctx=Context();rclpy.init(context=ctx,domain_id=181)
    p=tmp_path/'SYNTHETIC_TEST_ONLY.key';p.write_bytes(b'T'*32);p.chmod(0o600)
    arb=CommandArbiter(context=ctx,parameter_overrides=[Parameter('operator_key_path',value=str(p))])
    api=Node('agv_mobile_api',context=ctx);bridge=Node('cmd_vel_usb',context=ctx);keyboard=Node('agv_safe_keyboard',context=ctx)
    output=[];state={'zero_at':time.monotonic(),'status':{}}
    def zero(m):
        assert all(v==0. for v in (m.linear.x,m.linear.y,m.linear.z,m.angular.x,m.angular.y,m.angular.z))
        output.append(time.monotonic());state['zero_at']=time.monotonic()
    bridge.create_subscription(Twist,'/cmd_vel',zero,1)
    control=api.create_publisher(String,'/command/control',1)
    stop=api.create_publisher(Bool,'/command/stop',1)
    inputs={'WEB':api.create_publisher(String,'/command/input/web',1),'KEYBOARD':keyboard.create_publisher(String,'/command/input/keyboard',1)}
    api.create_subscription(String,'/command/status',lambda m:state.update(status=json.loads(m.data)),1)
    binding={'host_boot_id':'SYNTHETIC_TEST_ONLY','source_sha256':'c'*64,'epoch_nonce':'a'*32,'connection_epoch_nonce':'b'*32}
    def guard(_request,response):
        binding['epoch_nonce']=f'{int(time.monotonic()*10):032x}'
        response.success=True;response.message=json.dumps({'commissioning':{'context':binding,'commissioned':False,'motion_authorized':False},
            'hardware_verified':False,'latched':True,'blocked':True,'measurement_age_verified':True,
            'command_boundary':{'require_arbiter':True,'owner_fault':False},
            'stop_transaction':{'last_stop_ack_mono':state['zero_at'],'stationary_verified':time.monotonic()-state['zero_at']>1.1}})
        return response
    bridge.create_service(Trigger,'/ultrasonic/status',guard)
    ex=SingleThreadedExecutor(context=ctx)
    for n in (arb,api,bridge,keyboard):ex.add_node(n)
    def until(predicate,timeout=3):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            ex.spin_once(timeout_sec=.01)
            if predicate():return
        assert predicate(),state
    try:
        until(lambda:bool(state['status'].get('generation')) and not arb.graph() and output)
        for source in ('WEB','KEYBOARD'):
            lease=uuid.uuid4().hex;seq=1
            def emit(action,sequence):
                d={'version':1,'action':action,'source':source,'lease_id':lease,'sequence':sequence,
                   'issued_at':time.time(),'armed':False,'context':binding,'generation':state['status']['generation']}
                control.publish(String(data=sign_control(d,b'T'*32)))
            emit('select',seq);until(lambda:arb.mux.pending==(source,lease))
            start=time.monotonic();deadline=start+2.5;renew_at=start
            while arb.mux.phase=='SWITCHING' and time.monotonic()<deadline:
                if time.monotonic()>=renew_at:seq+=1;emit('renew',seq);renew_at=time.monotonic()+.1
                ex.spin_once(timeout_sec=.01)
            assert arb.mux.phase=='SELECTED' and arb.mux.source==source and not arb.mux.armed
            assert time.monotonic()-start>1.
            # Hold the source through multiple approval changes; all private frames zero.
            hold=time.monotonic()+1.2;input_seq=0
            while time.monotonic()<hold:
                if time.monotonic()>=renew_at:
                    seq+=1;emit('renew',seq);renew_at=time.monotonic()+.05
                    input_seq+=1;inputs[source].publish(String(data=input_message(source,lease,input_seq,0.,0.,time.time())))
                ex.spin_once(timeout_sec=.01)
                assert arb.mux.phase=='SELECTED' and not arb.mux.armed and not arb.health()[0]
            assert arb.authority_context['epoch_nonce']!=('a'*32)
        old=arb.generation;stop.publish(Bool(data=True));until(lambda:arb.generation!=old)
        assert arb.mux.phase=='STOPPED' and len(output)<=5
    finally:
        for n in (arb,api,bridge,keyboard):ex.remove_node(n);n.destroy_node()
        ex.shutdown();ctx.shutdown()
