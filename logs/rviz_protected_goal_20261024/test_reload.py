import importlib.util
from pathlib import Path
import pytest

def load():
 spec=importlib.util.spec_from_file_location('reload_test',Path.cwd()/'tools/nav2_rviz_isolate.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def good():
 return {'command_state':'STOPPED','nav_state':'FAILED','active_goal':None,'cancel_pending':False,'control':{'armed':False,'sequence_count':0,'command_mux':{'available':True,'armed':False,'phase':'STOPPED','active_source':None,'requested_source':None,'lease_id':None,'last_output':[0.,0.]}},'esp32':{'telemetry':{k:{'available':True,'value':0,'age_sec':.1} for k in ('pwm_left','pwm_right')}}}

def test_reload_accepts_stationary_acknowledged_failure_not_fake_idle():
 m=load();s=good();m.check_safe(s,{'web_authority':{'phase':'NONE'}});assert s['nav_state']=='FAILED'

@pytest.mark.parametrize('fault',['command_fault','goal','cancel','armed','owner','source','nonzero','stalePWM'])
def test_reload_never_mutates_unsafe_robot(fault):
 m=load();s=good();c={'web_authority':{'phase':'NONE'}}
 if fault=='command_fault':s['command_state']='FAULT'
 if fault=='goal':s['active_goal']={'x':1}
 if fault=='cancel':s['cancel_pending']=True
 if fault=='armed':s['control']['armed']=True
 if fault=='owner':c['web_authority']['phase']='READY'
 if fault=='source':s['control']['command_mux']['requested_source']='NAV2'
 if fault=='nonzero':s['control']['command_mux']['last_output']=[.01,0.]
 if fault=='stalePWM':s['esp32']['telemetry']['pwm_left']['age_sec']=1.
 with pytest.raises(RuntimeError):m.check_safe(s,c)

def test_rollback_accepts_bt_absent_after_terminated_stage():
 m=load();old={'bt_navigator':[{'pid':10,'argv':['/opt/ros/jazzy/lib/nav2_bt_navigator/bt_navigator','--ros-args']}]}
 argv,pid=m.choose_reload({},old,{'stage':'OLD_EXITED','new_bt_pid':None},True)
 assert argv==old['bt_navigator'][0]['argv'] and pid is None


def test_partial_startup_normalization_uses_actual_lifecycle_states_only():
 m=load();states={'controller_server':'active','smoother_server':'inactive','planner_server':'unconfigured','behavior_server':'active','bt_navigator':'unconfigured','velocity_smoother':'inactive'};calls=[]
 def transition(name,action):
  calls.append((name,action));states[name]='inactive' if action=='deactivate' else 'unconfigured'
 m.normalize_nodes(lambda n:states[n],transition)
 assert all(v=='unconfigured' for v in states.values())
 assert ('planner_server','cleanup') not in calls
 assert not any(n in ('amcl','map_server','cmd_vel_usb') for n,a in calls)


def test_rollback_refuses_untracked_replacement():
 m=load();old={'bt_navigator':[{'pid':10,'argv':['old']}]}
 with pytest.raises(RuntimeError):m.choose_reload({'bt_navigator':[{'pid':99,'argv':['unknown']}]},old,{'new_bt_pid':11},True)
