"""SYNTHETIC_TEST_ONLY: proposal profile, fake transport/native firmware, no ROS graph."""
import copy,json,subprocess,sys,time
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
import commissioning_operator_approval as issuer
from pi_esp32_bridge.commissioning_authorization import sign_payload
from pi_esp32_bridge.protocol import decode_frame
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.core import LeaseMux
from totet_command_arbiter.protocol import decode_input,input_message
from test_initial_trial_manual import trial_rig,review_rig
from test_manual_bridge_policy import manual_bridge
from test_manual_mux_policy import rig as mux_rig
from safe_keyboard_teleop import KeyLease
ROOT=Path(__file__).resolve().parents[2]
PROFILE='MAPPING_020_V1'
LIMITS={'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.05}

def proposal():
 g,p,c=trial_rig();p.update(command_profile=PROFILE,limits=LIMITS.copy());return g,p,c

def bridge():
 n,_=manual_bridge();g,p,c=proposal();assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 n.commissioning_gate=g;return n,c

def mux():
 n=mux_rig();n.guard['manual_approval'].update(acceptance_stage='INITIAL_TRIAL',command_profile=PROFILE,limits=LIMITS.copy())
 clock=[time.monotonic()];n.mux=LeaseMux(lambda:clock[0]);assert n.mux.select('KEYBOARD','a'*32,1)
 n.mux.tick(healthy=True,stationary=True,stop_ack_at=clock[0]);assert n.mux.renew('KEYBOARD','a'*32,2,armed=True)
 emitted=[];n.output=NS(publish=lambda m:emitted.append((m.linear.x,m.angular.z)));n.status_pub=NS(publish=lambda m:None)
 n.last_output=None;n.output_time=None;n.invalid_messages=0;n.generation='b'*32;n.arm_wall=0.
 return n,clock,emitted

def test_proposal_issuer_verifier_signed_profile_and_legacy_unchanged():
 g,r,c=review_rig();r['command_profile']=PROFILE
 p=issuer.review_payload(r,g.context(),None,scope='MANUAL_SUPERVISED',now=1000.)
 assert p['command_profile']==PROFILE and p['limits']==LIMITS and p['expires_at_unix']==1060.
 assert p['physical_checks']['command_loss_stop'] is False
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 assert g.manual_snapshot()['command_profile']==PROFILE
 old,token,c=trial_rig();assert old.accept(sign_payload(token,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 assert old.manual_velocity_allowed(.05,.05) and not old.manual_velocity_allowed(.20,0.)

@pytest.mark.parametrize('fault',['unsigned','missing_profile','wrong_profile','full_stage','limits','reverse','ttl','binding','cutoff','supervised','source'])
def test_proposal_rejects_missing_or_invalid_approval(fault):
 g,p,c=proposal()
 if fault=='missing_profile':p.pop('command_profile')
 if fault=='wrong_profile':p['command_profile']='UNKNOWN'
 if fault=='full_stage':p['acceptance_stage']='FULL_ACCEPTANCE' # false completed-stop check must reject full acceptance
 if fault=='limits':p['limits']['linear_m_s']=.21
 if fault=='reverse':p['limits']['reverse_m_s']=.08
 if fault=='ttl':p['expires_at_unix']=1060.1
 if fault=='binding':p['context']['source_sha256']='d'*64
 if fault=='cutoff':p['physical_checks']['physical_cutoff']=False
 if fault=='supervised':p['physical_checks']['supervised_trial']=False
 if fault=='source':p['allowed_sources']=['WEB']
 t=sign_payload(p,b'S'*32)
 if fault=='unsigned':t['signature']='0'*64
 assert not g.accept(t,scope='MANUAL_SUPERVISED',stationary=True)
 assert not g.manual_permission()

@pytest.mark.parametrize('v,w',[(.20,0.),(.20,.05),(-.03,-.05)])
def test_proposal_keyboard_protocol_mux_to_fake_bridge(v,w):
 n,c,out=mux();msg=input_message('KEYBOARD','a'*32,1,v,w,time.time());d=decode_input(msg,time.time());assert d
 assert n.mux.ingest('KEYBOARD','a'*32,1,c[0],d['linear'],d['angular']);n.tick();assert out==[(v,w)]
 b,bc=bridge();assert b.send_command(*out[-1]);assert tuple(map(float,decode_frame(b.ser.writes[-1]).fields[:2]))==(v,w)

@pytest.mark.parametrize('v,w',[(.2001,0.),(-.0301,0.),(0.,.0501),(float('nan'),0.)])
def test_proposal_bridge_rejects_overspeed_and_preserves_zero(v,w):
 n,c=bridge();n.send_command(v,w)
 assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000') and not n.commissioning_gate.manual_permission()

@pytest.mark.parametrize('event',['STOP','deadman','lease','missing_approval','old_profile'])
def test_proposal_mux_stop_deadman_lease_authority(event):
 n,c,out=mux();assert n.mux.ingest('KEYBOARD','a'*32,1,c[0],.20,0.)
 if event=='STOP':n.mux.stop('Priority STOP')
 if event=='deadman':c[0]+=.26;n.mux.renew('KEYBOARD','a'*32,3,armed=True)
 if event=='lease':c[0]+=.31
 if event=='missing_approval':n.guard['manual_approval']['authorized']=False
 if event=='old_profile':n.guard['manual_approval'].pop('command_profile');n.guard['manual_approval']['limits']={'linear_m_s':.05,'angular_rad_s':.05}
 n.tick();assert out and all(x==(0.,0.) for x in out) and not n.mux.armed

def test_proposal_without_signed_profile_full_acceptance_cannot_expand():
 n,c,out=mux();n.guard['manual_approval'].pop('command_profile');n.guard['manual_approval']['acceptance_stage']='FULL_ACCEPTANCE'
 assert n.mux.ingest('KEYBOARD','a'*32,1,c[0],.20,0.);n.tick();assert out==[(0.,0.)] and not n.mux.armed

@pytest.mark.parametrize('v', [.2001,-.0801])
def test_global_protocol_rejects_bounds(v):assert decode_input(input_message('KEYBOARD','a'*32,1,v,0.,time.time()),time.time()) is None

def test_keyboard_new_cli_and_conservative_reverse():
 k=KeyLease(.20,.05,reverse=.03);k.press('i',1.);assert k.command(1.1)==(.20,0.)
 k.press(',',2.);assert k.command(2.1)==(-.03,0.);assert k.command(2.3)==(0.,0.)
 p=subprocess.run([sys.executable,str(ROOT/'tools/safe_keyboard_teleop.py'),'--linear','0.20','--angular','0.05'],stdin=subprocess.DEVNULL,capture_output=True,text=True)
 assert p.returncode==2 and 'requires foreground terminal' in p.stderr

def test_actual_firmware_candidate_native(tmp_path):
 target=tmp_path/'native';p=subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-I',str(ROOT/'logs/ultrasonic_firmware_prep_20261012_0725/tests'),str(ROOT/'tools/tests/firmware_mapping020.cpp'),'-o',str(target)],capture_output=True,text=True)
 assert p.returncode==0,p.stderr
 p=subprocess.run([str(target)],capture_output=True,text=True);assert p.returncode==0,p.stdout+p.stderr
 assert 'NATIVE_MAPPING_CASES=12' in p.stdout


def test_official_proposal_template_never_approves_operator(capsys):
 assert issuer.main(['--template','--scope','MANUAL_SUPERVISED','--acceptance-stage','INITIAL_TRIAL','--command-profile',PROFILE])==0
 r=json.loads(capsys.readouterr().out);assert r['command_profile']==PROFILE
 assert not r['operator']['approved'] and not any(r['checks'].values())
 with pytest.raises(SystemExit) as exc:issuer.main(['--template','--scope','MOTION_TEST','--command-profile',PROFILE])
 assert exc.value.code==2


def test_proposal_expiry_revoke_and_profile_tamper():
 g,p,c=proposal();token=sign_payload(p,b'S'*32)
 tampered=copy.deepcopy(token);tampered['payload']['limits']['linear_m_s']=.21
 assert not g.accept(tampered,scope='MANUAL_SUPERVISED',stationary=True)
 assert g.accept(token,scope='MANUAL_SUPERVISED',stationary=True)
 c[0]+=60.;c[1]+=60.;assert not g.manual_permission()
 g.revoke('SYNTHETIC_RECONNECT',invalidate_connection=True);assert g.manual_profile is None


def test_new_source_keeps_single_cmd_vel_publisher_and_no_keyboard_twist():
 # Architecture invariant: inspect changed ROS constructors without starting ROS.
 import ast
 node=ast.parse((ROOT/'src/totet_command_arbiter/totet_command_arbiter/node.py').read_text())
 pubs=[n for n in ast.walk(node) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='create_publisher']
 twist=[n for n in pubs if n.args and isinstance(n.args[0],ast.Name) and n.args[0].id=='Twist']
 assert len(twist)==1 and isinstance(twist[0].args[1],ast.Name) and twist[0].args[1].id=='OUTPUT'
 source=(ROOT/'tools/safe_keyboard_teleop.py').read_text();assert "args.topic!='/command/input/keyboard'" in source


def test_explicit_full_proposal_needs_completed_stop_and_new_receipt():
 g,r,c=review_rig();r.update(command_profile=PROFILE,acceptance_stage='FULL_ACCEPTANCE')
 with pytest.raises(ValueError):issuer.review_payload(r,g.context(),None,scope='MANUAL_SUPERVISED',now=1000.)
 r['checks']['command_loss_stop']=True
 p=issuer.review_payload(r,g.context(),None,scope='MANUAL_SUPERVISED',now=1000.)
 assert p['expires_at_unix']==1300. and p['limits']==LIMITS
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 assert g.manual_velocity_allowed(.20,.05) and not g.manual_velocity_allowed(-.031,0.)
 assert not g.manual_velocity_allowed(.201,0.)


def test_explicit_full_proposal_mux_and_bridge_keep_caps():
 n,c,out=mux();n.guard['manual_approval']['acceptance_stage']='FULL_ACCEPTANCE'
 assert n.mux.ingest('KEYBOARD','a'*32,1,c[0],.20,0.);n.tick();assert out==[(.20,0.)]
 b,_=manual_bridge();g,p,c=proposal();p['acceptance_stage']='FULL_ACCEPTANCE';p['physical_checks']['command_loss_stop']=True;p['expires_at_unix']=1300.
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True);b.commissioning_gate=g
 b.send_command(.201,0.);assert decode_frame(b.ser.writes[-1]).fields[:2]==('0.0000','0.0000') and not g.manual_permission()


def test_legacy_full_bridge_keeps_original_forward_boundary():
 b,c=manual_bridge();b.send_command(.20,0.)
 assert decode_frame(b.ser.writes[-1]).fields[0]=='0.1000'
