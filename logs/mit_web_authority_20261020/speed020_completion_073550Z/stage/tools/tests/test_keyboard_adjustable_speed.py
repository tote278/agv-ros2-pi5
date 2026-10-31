"""Offline keyboard/client regression. No ROS node, serial or actual keys/motion."""
import json,time
from types import SimpleNamespace as NS
import pytest
from safe_keyboard_teleop import KeyLease
from totet_command_arbiter.client import LeaseInput
from test_manual_mux_policy import rig as mux_rig
from totet_command_arbiter.core import LeaseMux

LIMITS={'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.05}

def keyboard():return KeyLease(.20,.05,reverse=.03,adjustable=True)

def client(**changes):
 now=[10.];sent=[];c=LeaseInput('KEYBOARD',sent.append,clock=lambda:now[0],wall=lambda:1000.)
 state={'version':1,'issued_at':1000.,'phase':'SELECTED','lease_id':'a'*32,'active_source':'KEYBOARD','armed':True,'healthy':True,'armed_at_unix':999.,'motion_authorized':True,'command_profile':'MAPPING_020_V1','command_limits':LIMITS.copy()};state.update(changes)
 assert c.update(json.dumps(state));return c,now,sent

def test_start_at003_even_with_max020_and_hold_does_not_increase():
 k=keyboard();assert k.selected_linear==.03
 for i in range(20):k.press('i',i*.1);assert k.command(i*.1+.01)==(.03,0.)

@pytest.mark.parametrize('up,down',[('+','-'),('=','-'),('w','x')])
def test_speed_keys_step_clamp_zero_and_do_not_issue_motion(up,down):
 k=keyboard();k.press(up,1.);assert k.selected_linear==.05 and k.command(1.01)==(0.,0.)
 for i in range(20):k.press(up,2.+i*.01)
 assert k.selected_linear==.20;k.press('i',3.);assert k.command(3.01)==(.20,0.)
 for i in range(20):k.press(down,4.+i*.01)
 assert k.selected_linear==0.;k.press('i',5.);assert k.command(5.01)==(0.,0.)

@pytest.mark.parametrize('stop',['k',' ','deadman','health','authority'])
def test_stop_timeout_or_disarm_resets_speed_and_never_replays(stop):
 k=keyboard()
 for i in range(10):k.press('+',float(i))
 k.press('i',10.);assert k.command(10.1)==(.20,0.)
 if stop in ['k',' ']:k.press(stop,10.11)
 if stop=='deadman':k.command(10.26)
 if stop=='health':k.command(10.11,healthy=False)
 if stop=='authority':k.reset()
 assert k.command(10.27)==(0.,0.) and k.selected_linear==.03


def test_signed_caps_clamp_forward_reverse_and_turn():
 k=keyboard()
 for i in range(12):k.press('+',i,forward_limit=.07)
 assert k.selected_linear==.07
 k.press('u',20.);assert k.command(20.01,limits={'linear_m_s':.05,'reverse_m_s':.02,'angular_rad_s':.03})==(.05,.03)
 k.press('m',21.);assert k.command(21.01,limits={'linear_m_s':.05,'reverse_m_s':.02,'angular_rad_s':.03})==(-.02,-.03)


def test_production_lease_input_passes020_only_with_exact_authorized_profile():
 c,now,sent=client();assert c.send(.20,.05);assert json.loads(sent[-1])['linear']==.20

@pytest.mark.parametrize('changes',[{'motion_authorized':False},{'command_profile':None},{'command_limits':{'linear_m_s':.21,'reverse_m_s':.03,'angular_rad_s':.05}},{'armed':False},{'healthy':False},{'phase':'STOPPED'}])
def test_client_keeps_motion_gates(changes):
 c,now,sent=client(**changes);assert not c.send(.20,0.);assert not sent


def test_client_lease_stale_does_not_emit_cached_command():
 c,now,sent=client();assert c.send(.20,0.);now[0]+=.31;assert not c.send(.20,0.);assert len(sent)==1


def test_mux_status_exposes_actual_profile_caps_without_new_publisher():
 n=mux_rig();n.guard['manual_approval'].update(acceptance_stage='INITIAL_TRIAL',command_profile='MAPPING_020_V1',limits=LIMITS.copy())
 now=[time.monotonic()];n.mux=LeaseMux(lambda:now[0]);n.last_output=None;n.output_time=None;n.invalid_messages=0;n.generation='b'*32;n.arm_wall=0.
 states=[];n.output=NS(publish=lambda m:None);n.status_pub=NS(publish=lambda m:states.append(json.loads(m.data)))
 n.tick();assert states[-1]['command_profile']=='MAPPING_020_V1' and states[-1]['command_limits']==LIMITS and states[-1]['motion_authorized']
 n.guard['manual_approval']['authorized']=False;n.tick();assert states[-1]['command_limits']['linear_m_s']==0. and not states[-1]['motion_authorized']


def test_legacy_status_and_client_without_new_metadata_remain_compatible():
 n=mux_rig();n.guard['ultrasonic_role']='LEGACY_INTERLOCK';n.health=lambda:(True,True,time.monotonic())
 n.mux=LeaseMux(time.monotonic);n.last_output=None;n.output_time=None;n.invalid_messages=0;n.generation='b'*32;n.arm_wall=0.
 states=[];n.output=NS(publish=lambda m:None);n.status_pub=NS(publish=lambda m:states.append(json.loads(m.data)))
 n.tick();assert 'command_limits' not in states[-1]
 c,now,sent=client();s=c.state.copy()
 for k in ['command_limits','command_profile','motion_authorized']:s.pop(k)
 assert c.update(json.dumps(s));assert c.send(.10,.30) and not c.send(.20,0.)
