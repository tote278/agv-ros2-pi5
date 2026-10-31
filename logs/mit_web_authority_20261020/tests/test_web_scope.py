"""Synthetic-only signed receipt tests: no ROS, hardware or operator key."""
import importlib.util,sys,copy,os
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]/'staging'
p=ROOT/'src/pi_esp32_bridge/pi_esp32_bridge/commissioning_authorization.py'
spec=importlib.util.spec_from_file_location('web_test_gate',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
KEY=b'TEST_ONLY_NOT_OPERATOR_KEY_123456'[:32].ljust(32,b'_')

def rig():
 clock=[10.,1000.]
 gate=m.AuthorizationGate('host','a'*64,key=KEY,clock=lambda:clock[0],wall=lambda:clock[1])
 return gate,clock

def payload(g):
 return dict(version=1,scope=m.WEB_SCOPE,provenance='AUTHENTICATED_PIN_CLIENT',operator='PIN_SESSION',context=g.context(),
 issued_at_unix=1000.,expires_at_unix=1060.,web_session_id='b'*32,operation_mode='MAPPING_MANUAL',
 allowed_sources=['WEB'],control_mode='MANUAL_OPEN_LOOP',command_profile=m.WEB_PROFILE,limits=dict(m.WEB_LIMITS))

def accept(g,p,stop=True):return g.accept(m.sign_payload(p,KEY),scope=m.WEB_SCOPE,stationary=False,independent_stop_ready=stop)

def test_web_scope_limits_source_expiry_and_no_stationary_claim():
 g,t=rig();assert accept(g,payload(g))
 assert g.manual_permission('WEB') and not g.manual_permission('KEYBOARD')
 assert g.manual_velocity_allowed(.10,.15) and g.manual_velocity_allowed(-.03,0)
 assert not g.manual_velocity_allowed(.10001,0) and not g.manual_velocity_allowed(-.03001,0)
 assert not g.manual_velocity_allowed(0,.15001)
 assert not g.manual_snapshot()['operator_stationary_observed']
 t[:]=[71.,1061.];assert not g.manual_permission()

@pytest.mark.parametrize('field,value', [('allowed_sources',['KEYBOARD']),('scope','LOCAL_KEYBOARD'),('command_profile','MAPPING_020_V2'),('expires_at_unix',1301.),('web_session_id','client-supplied'),('issued_at_unix',990.)])
def test_wrong_scope_source_profile_ttl_session_rejected(field,value):
 g,_=rig();p=payload(g);p[field]=value;assert not accept(g,p)

def test_signature_stop_context_replay_revoke():
 g,_=rig();p=payload(g)
 assert not accept(g,p,False)
 bad=m.sign_payload(p,b'X'*32);assert not g.accept(bad,scope=m.WEB_SCOPE,stationary=True,independent_stop_ready=True)
 assert accept(g,p);assert not accept(g,p)
 g.revoke('TEST_ONLY');assert not accept(g,p)

def test_keyboard_original_schema_unchanged():
 g,_=rig();p=payload(g);p.pop('web_session_id')
 p.update(scope='LOCAL_KEYBOARD',provenance='AUTHENTICATED_LOCAL_TERMINAL',operator='uid:'+str(os.geteuid()),
 identity={'uid':os.geteuid(),'pid':123,'start_ticks':'123','tty':'/dev/pts/99'},local_session_id='c'*32,
 allowed_sources=['KEYBOARD'],command_profile='MAPPING_020_V2',limits=dict(m.LOCAL_MAPPING_LIMITS))
 assert g.accept(m.sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
 assert g.manual_permission('KEYBOARD') and not g.manual_permission('WEB')
 assert g.manual_velocity_allowed(.20,.15)
