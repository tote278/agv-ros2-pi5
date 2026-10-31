"""SYNTHETIC_TEST_ONLY: real verifier/issuer + fake serial; no ROS node/real files."""
import copy,json,time
from types import SimpleNamespace as NS
import pytest
import commissioning_operator_approval as issuer
from pi_esp32_bridge.commissioning_authorization import sign_payload
from pi_esp32_bridge.cmd_vel_usb import lock_transport_motion
from pi_esp32_bridge.protocol import decode_frame
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.core import LeaseMux
from test_manual_bridge_policy import grant_rig,manual_bridge
from test_manual_mux_policy import rig as mux_rig

LIMITS={'linear_m_s':.05,'angular_rad_s':.05}


def trial_rig():
 g,p,clock=grant_rig();p.update(acceptance_stage='INITIAL_TRIAL',allowed_sources=['KEYBOARD'],limits=LIMITS.copy(),expires_at_unix=1060.)
 p['physical_checks']['command_loss_stop']=False
 return g,p,clock


def review_rig():
 g,p,clock=trial_rig()
 r={'version':1,'provenance':'LIVE_RECORDED_PHYSICAL','context':g.context(),
    'operator':{'name':'SYNTHETIC_TEST_ONLY','approved':True,'scope':'MANUAL_SUPERVISED',
     'motor_power_off_confirmed':True,'arm_false_confirmed':True,'reviewed_at_unix':1000.},
    'checks':p['physical_checks'].copy(),'allowed_sources':['KEYBOARD'],'acceptance_stage':'INITIAL_TRIAL',
    'firmware_sha256':'b'*64,'hardware_sha256':'c'*64}
 return g,r,clock


def fake_trial_bridge():
 n,_=manual_bridge();g,p,clock=trial_rig();n.commissioning_gate=g
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 return n,clock


def test_initial_issuer_and_verifier_accept_honest_uncompleted_stop_check():
 g,r,clock=review_rig();p=issuer.review_payload(r,g.context(),None,scope='MANUAL_SUPERVISED',now=1000.)
 assert p['physical_checks']['command_loss_stop'] is False
 assert p['acceptance_stage']=='INITIAL_TRIAL' and p['expires_at_unix']==1060. and p['limits']==LIMITS
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 snap=g.manual_snapshot();assert snap['authorized'] and snap['acceptance_stage']=='INITIAL_TRIAL' and snap['limits']==LIMITS
 assert not g.commissioned and not snap['arm_action_sent'] and not g.manual_permission('WEB')


def test_initial_template_does_not_forge_any_physical_check():
 r=issuer.review_template('MANUAL_SUPERVISED',acceptance_stage='INITIAL_TRIAL')
 assert r['acceptance_stage']=='INITIAL_TRIAL' and r['allowed_sources']==['KEYBOARD']
 assert not any(r['checks'].values()) and r['operator']['approved'] is False


@pytest.mark.parametrize('fault',['cutoff','supervised','untruthful_completed','source','stage','stationary','binding','signature','ttl','limits','limits_missing','approval_provenance'])
def test_initial_verifier_rejects_invalid_trial(fault):
 g,p,c=trial_rig();stationary=True
 if fault=='cutoff':p['physical_checks']['physical_cutoff']=False
 if fault=='supervised':p['physical_checks']['supervised_trial']=False
 if fault=='untruthful_completed':p['physical_checks']['command_loss_stop']=True
 if fault=='source':p['allowed_sources']=['WEB']
 if fault=='stage':p['acceptance_stage']='UNKNOWN'
 if fault=='stationary':stationary=False
 if fault=='binding':p['context']['connection_epoch_nonce']='OLD_TEST_ONLY'
 if fault=='ttl':p['expires_at_unix']=1060.01
 if fault=='limits':p['limits']['linear_m_s']=.1
 if fault=='limits_missing':p.pop('limits')
 if fault=='approval_provenance':p['provenance']='SYNTHETIC_TEST_ONLY'
 token=sign_payload(p,b'S'*32)
 if fault=='signature':token['signature']='0'*64
 assert not g.accept(token,scope='MANUAL_SUPERVISED',stationary=stationary)
 assert not g.motion_authorized


@pytest.mark.parametrize('fault',['cutoff','supervised','source','stage','command_loss','hash'])
def test_initial_issuer_will_not_fill_missing_operator_evidence(fault):
 g,r,c=review_rig()
 if fault=='cutoff':r['checks']['physical_cutoff']=False
 if fault=='supervised':r['checks']['supervised_trial']=False
 if fault=='source':r['allowed_sources']=['KEYBOARD','WEB']
 if fault=='stage':r['acceptance_stage']='UNKNOWN'
 if fault=='command_loss':r['checks']['command_loss_stop']=None
 if fault=='hash':r['hardware_sha256']=None
 with pytest.raises(ValueError):issuer.review_payload(r,g.context(),None,scope='MANUAL_SUPERVISED',now=1000.)


def test_initial_trial_expires_at_sixty_seconds_and_cannot_replay():
 g,p,c=trial_rig();token=sign_payload(p,b'S'*32)
 assert g.accept(token,scope='MANUAL_SUPERVISED',stationary=True)
 assert not g.accept(token,scope='MANUAL_SUPERVISED',stationary=True)
 c[0]+=60.;c[1]+=60.;assert not g.manual_permission()


@pytest.mark.parametrize('v,w',[(.05,.05),(-.05,-.05),(.03,.05),(0.,0.)])
def test_initial_bridge_accepts_only_bounded_fake_output(v,w):
 n,c=fake_trial_bridge();n.send_command(v,w);f=decode_frame(n.ser.writes[-1])
 assert tuple(map(float,f.fields[:2]))==(v,w)


@pytest.mark.parametrize('v,w',[(.050001,0.),(-.050001,0.),(0.,.051),(0.,-.051),(float('nan'),0.),(1e100,0.)])
def test_initial_bridge_hard_limit_revokes_and_writes_only_zero(v,w):
 n,c=fake_trial_bridge();n.send_command(v,w)
 assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
 assert not n.commissioning_gate.manual_permission() and n.latest_command==(0.,0.)


@pytest.mark.parametrize('fault',['timeout','reconnect','stale','MCU_STOP'])
def test_initial_trial_preserves_existing_fault_stop_paths(fault):
 n,c=fake_trial_bridge();n.send_command(.01,0.)
 if fault=='timeout':n.last_cmd_time=time.monotonic()-1.;n.check_command_watchdog()
 if fault=='reconnect':lock_transport_motion(n,'UART_RECONNECT: TEST_ONLY')
 if fault=='stale':n._commissioning_stationary['at']-=1.;n.refresh_commissioning()
 if fault=='MCU_STOP':n._commissioning_stationary.update(at=time.monotonic(),safety_stop=True);n.refresh_commissioning()
 assert not n.commissioning_gate.manual_permission() and n.latest_command==(0.,0.)


def test_full_acceptance_without_command_loss_still_cannot_unlock():
 g,p,c=trial_rig();p.pop('acceptance_stage');p.pop('limits');p['expires_at_unix']=1300.
 assert not g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 p['physical_checks']['command_loss_stop']=True
 assert g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 assert g.manual_velocity_allowed(.1,.3) and g.manual_permission('KEYBOARD')


def trial_mux():
 n=mux_rig();n.guard['manual_approval'].update(acceptance_stage='INITIAL_TRIAL',limits=LIMITS.copy())
 return n


@pytest.mark.parametrize('fault',['limits','scope','stage'])
def test_initial_mux_rejects_bad_stage_metadata(fault):
 n=trial_mux()
 if fault=='limits':n.guard['manual_approval']['limits']['linear_m_s']=.1
 if fault=='scope':n.guard['manual_approval']['allowed_sources']=['KEYBOARD','WEB']
 if fault=='stage':n.guard['manual_approval']['acceptance_stage']='UNKNOWN'
 assert not n.health()[0]


def test_initial_mux_output_hard_limit_stops_before_publish():
 n=trial_mux();clock=[time.monotonic()];m=LeaseMux(lambda:clock[0]);n.mux=m
 assert m.select('KEYBOARD','a'*32,1);m.tick(healthy=True,stationary=True,stop_ack_at=clock[0]);assert m.renew('KEYBOARD','a'*32,2,armed=True)
 assert m.ingest('KEYBOARD','a'*32,1,clock[0],.1,.1)
 emitted=[];n.output=NS(publish=lambda msg:emitted.append((msg.linear.x,msg.angular.z)));n.status_pub=NS(publish=lambda msg:None)
 n.last_output=None;n.output_time=None;n.invalid_messages=0;n.generation='b'*32;n.arm_wall=0.
 n.tick()
 assert emitted and all(v==(0.,0.) for v in emitted) and not m.armed


def test_official_cli_template_and_signed_trial_keep_false_check(tmp_path,monkeypatch,capsys):
 # Only temporary SYNTHETIC key/receipt. No real operator path or ROS access.
 g,r,c=review_rig();monkeypatch.setattr(issuer.time,'time',lambda:1000.)
 assert issuer.main(['--template','--scope','MANUAL_SUPERVISED','--acceptance-stage','INITIAL_TRIAL'])==0
 template=json.loads(capsys.readouterr().out);assert template['acceptance_stage']=='INITIAL_TRIAL'
 assert not any(template['checks'].values()) and template['operator']['approved'] is False
 tmp_path.chmod(0o700);key=tmp_path/'SYNTHETIC_ONLY.key';key.write_bytes(b'S'*32);key.chmod(0o600)
 review=tmp_path/'review.json';review.write_text(json.dumps(r));context=tmp_path/'context.json';context.write_text(json.dumps(g.context()))
 output=tmp_path/'SYNTHETIC_ONLY_receipt.json'
 args=['--issue','--scope','MANUAL_SUPERVISED','--acceptance-stage','INITIAL_TRIAL','--key',str(key),'--review',str(review),'--context',str(context),'--output',str(output),'--operator-name','SYNTHETIC_TEST_ONLY','--operator-approval-confirmed']
 assert issuer.main(args)==0
 token=json.loads(output.read_text());assert token['payload']['physical_checks']['command_loss_stop'] is False
 assert output.stat().st_mode&0o777==0o600
 assert g.accept(token,scope='MANUAL_SUPERVISED',stationary=True)
 assert not g.commissioned and not g.manual_snapshot()['arm_action_sent']


def test_initial_false_check_cannot_be_transformed_to_full_by_stage_tamper():
 g,p,c=trial_rig();token=sign_payload(p,b'S'*32);token['payload']['acceptance_stage']='FULL_ACCEPTANCE'
 assert not g.accept(token,scope='MANUAL_SUPERVISED',stationary=True)
 # Even a separately signed FULL_ACCEPTANCE still needs actual completed check.
 assert not g.accept(sign_payload(token['payload'],b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)


def test_full_acceptance_invalid_number_keeps_existing_zero_sanitization_policy():
 n,c=manual_bridge();n.send_command(float('nan'),0.)
 assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
 assert n.commissioning_gate.manual_permission()


def test_speed005_verifier_rejects_old003_receipt_even_with_valid_signature():
 g,p,c=trial_rig();p['limits']['linear_m_s']=.03
 assert not g.accept(sign_payload(p,b'S'*32),scope='MANUAL_SUPERVISED',stationary=True)
 assert not g.manual_permission()


def test_speed005_mux_rejects_old003_metadata():
 n=trial_mux();n.guard['manual_approval']['limits']['linear_m_s']=.03
 assert not n.health()[0]


@pytest.mark.parametrize('v,w,allowed',[(.05,.05,True),(-.05,-.05,True),(.050001,0.,False),(-.050001,0.,False),(0.,.050001,False)])
def test_speed005_mux_enforces_new_linear_and_unchanged_angular_limit(v,w,allowed):
 n=trial_mux();clock=[time.monotonic()];m=LeaseMux(lambda:clock[0]);n.mux=m
 assert m.select('KEYBOARD','a'*32,1);m.tick(healthy=True,stationary=True,stop_ack_at=clock[0]);assert m.renew('KEYBOARD','a'*32,2,armed=True)
 assert m.ingest('KEYBOARD','a'*32,1,clock[0],v,w)
 emitted=[];n.output=NS(publish=lambda msg:emitted.append((msg.linear.x,msg.angular.z)));n.status_pub=NS(publish=lambda msg:None)
 n.last_output=None;n.output_time=None;n.invalid_messages=0;n.generation='b'*32;n.arm_wall=0.
 n.tick()
 if allowed:assert emitted==[(v,w)] and m.armed
 else:assert emitted and all(x==(0.,0.) for x in emitted) and not m.armed
