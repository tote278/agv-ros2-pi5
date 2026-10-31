"""Regression reproduction of the blocked-motion failure, never ROS publishers."""
import sys,time,threading,json
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'mobile_app/backend'),str(ROOT/'src/totet_command_arbiter'),str(ROOT/'src/pi_esp32_bridge')]
import agv_mobile_api as api
from totet_command_arbiter.client import LeaseInput
from totet_command_arbiter.nav2_input import Nav2Input
from geometry_msgs.msg import Twist

@pytest.mark.parametrize('state,emits',[
 ({'phase':'STOPPED','active_source':None,'armed':False},False),
 ({'phase':'SWITCHING','active_source':None,'armed':False},False),
 ({'phase':'SELECTED','active_source':'NAV2','armed':False},False),
 ({'phase':'SELECTED','active_source':'WEB','armed':True},False),
 ({'phase':'SELECTED','active_source':'NAV2','armed':True,'healthy':False},False),
 ({'phase':'SELECTED','active_source':'NAV2','armed':True},True)])
def test_nav2_path_velocity_cannot_pass_without_selected_armed_lease(state,emits):
 sent=[];client=LeaseInput('NAV2',sent.append)
 base={'version':1,'issued_at':time.time(),'lease_id':'a'*32,'phase':'SELECTED','active_source':'NAV2','armed':True,'healthy':True,'armed_at_unix':time.time()-1,'command_profile':'NAV2_EXISTING_V1','motion_authorized':True,'command_limits':{'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30}}
 base.update(state);client.update(json.dumps(base))
 node=object.__new__(Nav2Input);node.client=client
 node.get_publishers_info_by_topic=lambda _: [NS(node_name='velocity_smoother',node_namespace='/')]
 msg=Twist();msg.linear.x=.1
 node.velocity(msg,{'source_timestamp':int(time.time()*1e9)})
 assert bool(sent)==emits
 if sent:assert json.loads(sent[0])['source']=='NAV2'

def test_external_aborted_goal_sets_api_fault_and_requires_explicit_stop():
 b=object.__new__(api.RosBridge);b.lock=threading.RLock();b.active_goal=None
 status=NS(status_list=[NS(status=6,goal_info=NS(stamp=NS(sec=1792860578,nanosec=0)))])
 b._nav_status_callback(status)
 assert b.nav_state=='FAILED' and b.action_phase=='ABORTED'
 arb=api.CommandArbiter(api.StructuredEventLog())
 assert arb.sync(b.nav_state,False)=='FAULT'
 assert arb.request_navigation()[0] is False
 arb.stopped('TEST_ONLY operator STOP')
 assert arb.sync(b.nav_state,False)=='STOPPED'
 assert b.nav_state=='FAILED' # Real Nav2 failure is retained, not fabricated IDLE.
