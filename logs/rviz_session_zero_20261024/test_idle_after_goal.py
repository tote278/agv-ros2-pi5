import sys,importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
sys.path[:0]=[str(Path.cwd()/'mobile_app/backend'),str(Path.cwd()/'tools'),str(Path.cwd()/'src/pi_esp32_bridge')]
import mit_sessions as ms
spec=importlib.util.spec_from_file_location('existing_idle_fixture',Path.cwd()/'logs/nav2_operator_flow_20261024/test_activity.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
rig=base.rig

def configure(r,g):
 m={'available':True,'graph_errors':[],'phase':'SELECTED','active_source':'NAV2','armed':True,'last_output':[0.,0.],'lease_id':'TEST','generation':'TEST'}
 rs={'manual_approval':{'scope':'NAVIGATION_SUPERVISED','authorized':True,'navigation_session_id':'sid'},'context':{},'stop_transaction':{'navigation_start_ready':True}}
 raw={'nav_state':'NAVIGATING','robot_safety':{'fresh':True,'status':rs}}
 r.bridge.snapshot=lambda:raw;r.bridge.command_mux=NS(snapshot=lambda:m,stop=lambda:m.update(phase='STOPPED',active_source=None));r.bridge.cancel=lambda:(True,'TEST only')
 g.update(scope='NAVIGATION_SUPERVISED',session='sid',context={},deadline=105.)
 return raw

def test_long_goal_then_pause_new_click_gets_same_idle_window_and_receipt(rig):
 c,r,g,t=rig;raw=configure(r,g)
 for at in (110,120,140):
  t[0]=at;r.control_connections['operator']['ping']=at;ms.advance_web(r);assert g['phase']=='READY'
 t[0]=141;raw['nav_state']='SUCCEEDED';r.control_connections['operator']['ping']=141;ms.advance_web(r)
 assert g['phase']=='READY' # completion is not30seconds of operator inactivity
 assert g['expires']==220 and g['activity']==100 # no forged human action/receipt renewal
 t[0]=146;r.control_connections['operator']['ping']=146
 assert ms.navigation_operator_activity(r,'TEST_ONLY','GOAL_EDIT')
 assert g['activity']==146 and g['expires']==220


def test_completed_goal_still_expires_when_operator_really_abandons_or_receipt_expires(rig):
 c,r,g,t=rig;raw=configure(r,g)
 t[0]=140;r.control_connections['operator']['ping']=140;ms.advance_web(r)
 raw['nav_state']='SUCCEEDED';t[0]=141;r.control_connections['operator']['ping']=141;ms.advance_web(r)
 assert g['phase']=='READY'
 t[0]=172;r.control_connections['operator']['ping']=172;ms.advance_web(r)
 assert g['phase']=='RELEASING' and g['reason']=='WEB_IDLE_TIMEOUT'
 assert g['expires']==220 and g['activity']==100

import pytest
@pytest.mark.parametrize('fault',['receipt','heartbeat'])
def test_completion_grace_never_renews_expired_authority_or_connection(rig,fault):
 c,r,g,t=rig;raw=configure(r,g)
 t[0]=140;r.control_connections['operator']['ping']=140;ms.advance_web(r)
 raw['nav_state']='SUCCEEDED';t[0]=141;r.control_connections['operator']['ping']=141;ms.advance_web(r)
 assert g['phase']=='READY'
 if fault=='receipt':t[0]=221;r.control_connections['operator']['ping']=221
 else:t[0]=145
 ms.advance_web(r)
 assert g['phase']=='RELEASING'
 assert g['reason']==('WEB_SESSION_EXPIRED' if fault=='receipt' else 'WEB_HEARTBEAT_TIMEOUT')
 assert g['expires']==220 and g['activity']==100
