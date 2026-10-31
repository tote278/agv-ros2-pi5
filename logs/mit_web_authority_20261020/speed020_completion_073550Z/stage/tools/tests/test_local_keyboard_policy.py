"""New terminal-only policy; TEST_ONLY keys, pure gates, no ROS/serial/motion."""
import copy
from types import SimpleNamespace as NS
import pytest
from pi_esp32_bridge.commissioning_authorization import AuthorizationGate, sign_payload
from totet_command_arbiter.node import manual_trial_metadata, CommandArbiter

KEY=b'TEST_ONLY_LOCAL_POLICY_KEY_32BYTE!'
KEY=KEY[:32]
LIMITS={'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.05}


def fixture():
    wall=[1000.];clock=[10.]
    gate=AuthorizationGate('BOOT_TEST_ONLY','a'*64,KEY,clock=lambda:clock[0],wall=lambda:wall[0])
    payload={'version':1,'scope':'LOCAL_KEYBOARD','provenance':'AUTHENTICATED_LOCAL_TERMINAL',
        'operator':'uid:1000','context':gate.context(),'issued_at_unix':1000.,'expires_at_unix':1300.,
        'identity':{'uid':1000,'pid':123,'start_ticks':'1234','tty':'/dev/pts/9'},
        'local_session_id':'b'*32,'operation_mode':'MAPPING_MANUAL','allowed_sources':['KEYBOARD'],
        'control_mode':'MANUAL_OPEN_LOOP','command_profile':'MAPPING_020_V1','limits':dict(LIMITS)}
    return gate,payload,wall,clock


def test_local_role_grants_only_signed_keyboard_without_faking_physical_review():
    g,p,*_=fixture()
    assert g.accept(sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
    snapshot=g.manual_snapshot()
    assert snapshot['scope']=='LOCAL_KEYBOARD' and snapshot['local_session_id']=='b'*32
    assert snapshot['operator_stationary_observed'] is False and snapshot['odometry_trusted'] is False
    assert snapshot['physical_verification']=='NOT_ASSERTED_BY_LOCAL_AUTH'
    assert g.manual_permission('KEYBOARD') and not g.manual_permission('WEB')
    assert g.manual_velocity_allowed(.20,.05) and not g.manual_velocity_allowed(.201,0)


@pytest.mark.parametrize('fault',['no_stop','wrong_source','context','signature','ttl','physical_claim'])
def test_terminal_role_does_not_bypass_stop_binding_scope_or_expiry(fault):
    g,p,*_=fixture();stop=True
    if fault=='no_stop':stop=False
    if fault=='wrong_source':p['allowed_sources']=['WEB']
    if fault=='context':p['context']['epoch_nonce']='OLD'
    if fault=='ttl':p['expires_at_unix']=1301.
    if fault=='physical_claim':p['physical_checks']={'stationary_observed':True}
    token=sign_payload(p,KEY)
    if fault=='signature':token['signature']='0'*64
    assert not g.accept(token,scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=stop)
    assert not g.manual_permission()


def test_local_authorization_expiry_and_reconnect_still_revoke():
    g,p,w,c=fixture()
    assert g.accept(sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
    w[0]=1301.;c[0]=311.
    assert not g.manual_permission()
    g,p,*_=fixture();assert g.accept(sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
    g.revoke('TEST_ONLY reconnect',invalidate_connection=True)
    assert not g.manual_permission()


def test_mux_local_scope_needs_explicit_metadata_and_session_binding():
    g,p,*_=fixture()
    assert g.accept(sign_payload(p,KEY),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
    approval=g.manual_snapshot();valid,limits=manual_trial_metadata(approval)
    assert valid and limits==LIMITS
    bad=copy.deepcopy(approval);bad['allowed_sources']=['WEB']
    assert manual_trial_metadata(bad)[0] is False
