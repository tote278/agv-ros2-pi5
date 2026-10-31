"""One focused fake-only acceptance route; production key/PIN/ROS untouched."""
import importlib.util
from pathlib import Path
import threading
from types import SimpleNamespace as NS
P=Path('/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/web_release_nav2_fix/tests')
def load(name,file):
 spec=importlib.util.spec_from_file_location(name,P/file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
fixtures=load('acceptance_previous_fixtures','conftest.py');review_mod=load('acceptance_previous_review','test_nav_review.py')
rig=fixtures.rig
review=review_mod.review

def test_nav_acceptance_official_issuer_select_arm_goal_feedback_cancel_stop_fake_only(review):
 # Actual official issuer/verifier + API handlers, with test-only key/PIN/transport.
 # This asserts missing-review denial; explicit review; STOP/ACK; SELECTED;
 # no Goal before fake operator ARM; confirmed Goal dispatch; TTL fail closed.
 review_mod.test_web_release_nav_review_issuer_select_arm_goal_contract_fake_only(review)
 r,g,s,rs,m,calls,proof,private,request=review
 import agv_mobile_api as api
 from fastapi.testclient import TestClient
 b=object.__new__(api.RosBridge);b.lock=threading.RLock();b.cancel_pending=False
 api.RosBridge._goal_feedback(b,NS(feedback=NS(distance_remaining=.7,navigation_time=NS(sec=2,nanosec=0),estimated_time_remaining=NS(sec=4,nanosec=500000000))))
 assert b.distance_remaining==.7 and b.estimated_time_remaining==4.5 and b.action_phase=='EXECUTING'
 cancels=[]
 r.bridge.cancel=lambda:(cancels.append('FAKE_ACTION_CANCEL') or True,'Cancel requested')
 canceled=TestClient(r.test_app).post('/api/v1/nav/cancel')
 assert canceled.status_code==200 and cancels==['FAKE_ACTION_CANCEL']
 # Actual RosBridge.stop: sole existing mux STOP + zero + ActionCancel.
 order=[]
 b.command_mux=NS(stop=lambda:order.append('MUX_PRIORITY_STOP'))
 b.stop_status={'state':'IDLE'};b.snapshot=lambda:{'robot_safety':{'status':{'stop_transaction':{'last_stop_ack_mono':1.}}}}
 b.teleop=NS(stop=lambda:order.append('ZERO'));b.cancel=lambda:(order.append('ACTION_CANCEL') or True,'Cancel requested')
 b._safe_stop_worker=lambda:None
 stopped=api.RosBridge.stop(b)
 assert order==['MUX_PRIORITY_STOP','ZERO','ACTION_CANCEL'] and stopped['state']=='STOPPING' and stopped['stopped'] is False
 assert r.arm_owner is None # fake TTL expiry was not auto-ARM'ed
