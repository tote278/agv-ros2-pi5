"""SYNTHETIC_TEST_ONLY receipts/keys; no real commissioning, ROS or serial."""
import copy
import hashlib
import hmac
import json
from types import SimpleNamespace as NS

import pytest
from pi_esp32_bridge.commissioning_authorization import AuthorizationGate, sign_payload

KEY=b'TEST_ONLY_KEY_NOT_FOR_PRODUCTION!'
KEY=hashlib.sha256(KEY).digest()


def status(seq=1,up=10000,distance=.4):
    return {'measurement_age_verified':True,'measurement_sequence':seq,'esp32_uptime_ms':up,
            'channels':{name:{'state':'VALID','source_state':'VALID','distance_m':distance,'age_sec':.1,
                              'transport_delay_sec':0.} for name in ('left','center','right')}}


@pytest.fixture
def gate():
    clock=[100.];wall=[1000.]
    g=AuthorizationGate('MOCK_HOST_BOOT','a'*64,key=KEY,clock=lambda:clock[0],wall=lambda:wall[0])
    for i in range(5):
        clock[0]=100+i*.25;wall[0]=1000+i*.25
        g.observe(status(1+i*5,10000+i*250))
    return g,clock,wall


def token(g,scope='ULTRASONIC_COMMISSIONING'):
    body={'version':1,'scope':scope,'operator':'MOCK_OPERATOR','context':g.context(),
          'issued_at_unix':g.wall(),'expires_at_unix':g.wall()+120,
          'firmware_sha256':'b'*64,'hardware_sha256':'c'*64,'evidence_review_sha256':'d'*64,
          'provenance':'LIVE_PHYSICAL_OPERATOR_REVIEW',
          'commissioning_token_sha256':g.commissioning_digest if scope=='MOTION_TEST' else None}
    return sign_payload(body,KEY)


def test_commissioning_is_separate_from_motion_and_never_releases_latch(gate):
    g,_,_=gate
    assert g.accept(token(g),scope='ULTRASONIC_COMMISSIONING',stationary=True)
    assert g.commissioned and not g.motion_authorized
    assert g.accept(token(g,'MOTION_TEST'),scope='MOTION_TEST',stationary=True)
    assert g.motion_authorized
    assert g.snapshot()['arm_action_sent'] is False


@pytest.mark.parametrize('fault',['signature','host_boot','epoch','source','scope','provenance',
                                   'future','expired','long_ttl','bool_version','missing_proof','moving'])
def test_unapproved_or_wrong_bound_tokens_fail_closed(gate,fault):
    g,_,_=gate;t=token(g);p=t['payload']
    if fault=='signature':t['signature']='0'*64
    elif fault in ('host_boot','epoch','source'):
        field={'host_boot':'host_boot_id','epoch':'epoch_nonce','source':'source_sha256'}[fault]
        p['context'][field]='wrong';t=sign_payload(p,KEY)
    elif fault=='scope':p['scope']='ARM';t=sign_payload(p,KEY)
    elif fault=='provenance':p['provenance']='SYNTHETIC_TEST_ONLY';t=sign_payload(p,KEY)
    elif fault=='future':p['issued_at_unix']+=10;t=sign_payload(p,KEY)
    elif fault=='expired':p['expires_at_unix']=g.wall()-1;t=sign_payload(p,KEY)
    elif fault=='long_ttl':p['expires_at_unix']=g.wall()+3600;t=sign_payload(p,KEY)
    elif fault=='bool_version':p['version']=True;t=sign_payload(p,KEY)
    elif fault=='missing_proof':p.pop('firmware_sha256');t=sign_payload(p,KEY)
    assert not g.accept(t,scope='ULTRASONIC_COMMISSIONING',stationary=fault!='moving')
    assert not g.commissioned and not g.motion_authorized


def test_missing_key_or_uncleared_sensors_cannot_commission(gate):
    g,_,_=gate;receipt=token(g);g.key=None
    assert not g.accept(receipt,scope='ULTRASONIC_COMMISSIONING',stationary=True)
    g.key=KEY;g.observe(status(22,11050,.114))
    assert not g.accept(receipt,scope='ULTRASONIC_COMMISSIONING',stationary=True)


@pytest.mark.parametrize('fault',['HELLO','RECONNECT','UART_ERR','invalid_sensor','stale','TTL','backward_clock'])
def test_issued_commissioning_revokes_without_auto_recovery(gate,fault):
    g,clock,wall=gate;receipt=token(g)
    assert g.accept(receipt,scope='ULTRASONIC_COMMISSIONING',stationary=True)
    old_epoch=g.context()['epoch_nonce']
    if fault in ('HELLO','RECONNECT','UART_ERR'):g.revoke(fault)
    elif fault=='invalid_sensor':
        s=status(22,11050);s['channels']['center']['source_state']='TIMEOUT';s['channels']['center']['distance_m']=None
        g.observe(s)
    elif fault=='stale':clock[0]+=.501;g.maintain(status(21,11000))
    elif fault=='TTL':clock[0]+=121;wall[0]+=121;g.maintain(status(22,11050))
    elif fault=='backward_clock':clock[0]-=1;g.maintain(status())
    assert not g.commissioned and not g.motion_authorized
    assert g.context()['epoch_nonce']!=old_epoch
    clock[0]+=2;wall[0]+=2;g.observe(status(23,11200))
    assert not g.accept(receipt,scope='ULTRASONIC_COMMISSIONING',stationary=True)


def test_motion_receipt_must_reference_current_commissioning_and_cannot_come_first(gate):
    g,_,_=gate
    assert not g.accept(token(g,'MOTION_TEST'),scope='MOTION_TEST',stationary=True)
    assert g.accept(token(g),scope='ULTRASONIC_COMMISSIONING',stationary=True)
    p=token(g,'MOTION_TEST')['payload'];p['commissioning_token_sha256']='e'*64
    assert not g.accept(sign_payload(p,KEY),scope='MOTION_TEST',stationary=True)


def test_duplicate_cached_status_cannot_renew_measurement_age(gate):
    g,clock,_=gate
    assert g.accept(token(g),scope='ULTRASONIC_COMMISSIONING',stationary=True)
    for _ in range(6):clock[0]+=.1;g.observe(status(21,11000))
    assert not g.commissioned


def test_signed_receipt_is_single_use_and_cannot_reset_or_extend_existing_grants(gate):
    g,_,_=gate;hardware=token(g)
    assert g.accept(hardware,scope='ULTRASONIC_COMMISSIONING',stationary=True)
    assert g.accept(token(g,'MOTION_TEST'),scope='MOTION_TEST',stationary=True)
    old_deadline=dict(g.deadlines)
    assert not g.accept(hardware,scope='ULTRASONIC_COMMISSIONING',stationary=True)
    assert g.deadlines==old_deadline and g.motion_authorized


def test_sensor_fault_revokes_approval_but_retains_current_connection_proof(gate):
    g,_,_=gate;context=g.context()
    assert 'connection_epoch_nonce' in context
    assert g.accept(token(g),scope='ULTRASONIC_COMMISSIONING',stationary=True)
    bad=status(22,11050);bad['channels']['left']['source_state']='TIMEOUT'
    g.observe(bad)
    assert g.context()['epoch_nonce']!=context['epoch_nonce']
    assert g.context()['connection_epoch_nonce']==context['connection_epoch_nonce']
    g.revoke('HELLO',invalidate_connection=True)
    assert g.context()['connection_epoch_nonce']!=context['connection_epoch_nonce']
