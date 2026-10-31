"""MOCK ONLY operator review/bytes. No real key/receipt or physical approval."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time
import pytest


@pytest.fixture
def module():
    path=Path(__file__).resolve().parents[1]/'commissioning_operator_approval.py'
    spec=importlib.util.spec_from_file_location('operator_approval',path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def review(tmp_path):
    context={'host_boot_id':'MOCK_BOOT','source_sha256':'a'*64,'epoch_nonce':'MOCK_EPOCH','connection_epoch_nonce':'MOCK_CONNECTION',
             'measurement_sequence':100,'esp32_uptime_ms':10000}
    refs={}
    names=['firmware_image','current_boot_readback','baseline_left','baseline_center',
           'baseline_right','current_geometry','current_stationary_status','current_motion_acceptance']
    for name in names:
        raw=b'MOCK_FIRMWARE' if name in ('firmware_image','current_boot_readback') else (name+' MOCK ONLY').encode()
        path=tmp_path/(name+'.bin');path.write_bytes(raw)
        kind='HISTORICAL_PHYSICAL' if name.startswith('baseline') or name=='firmware_image' else 'CURRENT_BOOT_PHYSICAL'
        refs[name]={'path':path.name,'sha256':hashlib.sha256(raw).hexdigest(),'provenance':kind,
                    'epoch_nonce':(context['connection_epoch_nonce'] if name in ('current_boot_readback','current_geometry') else context['epoch_nonce']) if kind=='CURRENT_BOOT_PHYSICAL' else None}
    doc={'version':1,'provenance':'LIVE_RECORDED_PHYSICAL','context':context,
         'operator':{'name':'MOCK_OPERATOR','approved':True,'scope':'ULTRASONIC_COMMISSIONING',
                     'motor_power_off_confirmed':True,'arm_false_confirmed':True,'reviewed_at_unix':1000.},
         'checks':{k:True for k in ('hardware_electronics_unchanged_since_baseline',
            'all_three_channels_fail_closed_verified','current_geometry_and_low_obstacle_coverage_verified',
            'stop_latch_and_explicit_ack_verified','current_boot_firmware_proof_verified','motion_safety_conditions_accepted')},
         'firmware_sha256':refs['firmware_image']['sha256'],'hardware_sha256':refs['current_geometry']['sha256'],
         'artifacts':refs}
    return doc,context,tmp_path


def test_past_baseline_can_be_reused_but_current_boot_refs_must_match(module,review):
    doc,context,root=review
    payload=module.review_payload(doc,context,root,scope='ULTRASONIC_COMMISSIONING',now=1001.)
    assert payload['firmware_sha256']==doc['firmware_sha256']
    assert payload['scope']=='ULTRASONIC_COMMISSIONING' and payload['expires_at_unix']==1301.
    assert payload['commissioning_token_sha256'] is None
    assert doc['operator']['scope']=='ULTRASONIC_COMMISSIONING' # no mutation/normalizedfake timestamps


@pytest.mark.parametrize('fault',['not_approved','arm_not_false','motor_on','geometry_unknown',
    'bad_epoch','synthetic','changed_artifact','missing_baseline','same_readback_file','old_review','wrong_scope'])
def test_incomplete_or_changed_evidence_cannot_be_signed(module,review,fault):
    doc,context,root=review
    if fault=='not_approved':doc['operator']['approved']=False
    elif fault=='arm_not_false':doc['operator']['arm_false_confirmed']=False
    elif fault=='motor_on':doc['operator']['motor_power_off_confirmed']=False
    elif fault=='geometry_unknown':doc['checks']['current_geometry_and_low_obstacle_coverage_verified']=False
    elif fault=='bad_epoch':doc['artifacts']['current_stationary_status']['epoch_nonce']='old'
    elif fault=='synthetic':doc['provenance']='SYNTHETIC_TEST_ONLY'
    elif fault=='changed_artifact':(root/doc['artifacts']['baseline_left']['path']).write_bytes(b'changed')
    elif fault=='missing_baseline':del doc['artifacts']['baseline_right']
    elif fault=='same_readback_file':doc['artifacts']['current_boot_readback']['path']=doc['artifacts']['firmware_image']['path']
    elif fault=='old_review':doc['operator']['reviewed_at_unix']=-1000.
    elif fault=='wrong_scope':doc['operator']['scope']='ARM'
    with pytest.raises(ValueError):module.review_payload(doc,context,root,scope='ULTRASONIC_COMMISSIONING',now=1001.)


def test_motion_needs_separate_approval_current_acceptance_and_commission_digest(module,review):
    doc,context,root=review
    with pytest.raises(ValueError):module.review_payload(doc,context,root,scope='MOTION_TEST',now=1001.)
    doc['operator']['scope']='MOTION_TEST';doc['commissioning_token_sha256']='e'*64
    payload=module.review_payload(doc,context,root,scope='MOTION_TEST',now=1001.)
    assert payload['commissioning_token_sha256']=='e'*64
    doc['checks']['motion_safety_conditions_accepted']=False
    with pytest.raises(ValueError):module.review_payload(doc,context,root,scope='MOTION_TEST',now=1001.)


def test_private_output_exclusive_and_never_overwrites_old_evidence(module,tmp_path):
    path=tmp_path/'MOCK_ONLY.json'
    module.write_private_new(path,b'MOCK ONLY')
    assert path.stat().st_mode&0o777==0o600
    with pytest.raises(FileExistsError):module.write_private_new(path,b'overwrite')
    assert path.read_bytes()==b'MOCK ONLY'


def test_private_output_rejects_group_or_world_accessible_parent(module,tmp_path):
    parent=tmp_path/'public';parent.mkdir();parent.chmod(0o755)
    path=parent/'receipt.json'
    with pytest.raises(ValueError,match='private directory'):
        module.write_private_new(path,b'MOCK ONLY')
    assert not path.exists()


@pytest.mark.parametrize('alias',['relative_alias','hardlink'])
def test_current_readback_cannot_be_same_image_by_alias_or_hardlink(module,review,alias):
    import os
    doc,context,root=review;image=doc['artifacts']['firmware_image']['path']
    if alias=='relative_alias':doc['artifacts']['current_boot_readback']['path']='./'+image
    else:
        dest=root/'same_image_hardlink.bin';os.link(root/image,dest)
        doc['artifacts']['current_boot_readback']['path']=dest.name
    with pytest.raises(ValueError):module.review_payload(doc,context,root,scope='ULTRASONIC_COMMISSIONING',now=1001.)


@pytest.fixture
def manual_review():
    context={'host_boot_id':'MOCK_BOOT','source_sha256':'a'*64,
             'epoch_nonce':'MOCK_EPOCH','connection_epoch_nonce':'MOCK_CONNECTION'}
    doc={'version':1,'provenance':'LIVE_RECORDED_PHYSICAL','context':dict(context),
         'operator':{'name':'MOCK_OPERATOR','approved':True,'scope':'MANUAL_SUPERVISED',
                     'motor_power_off_confirmed':True,'arm_false_confirmed':True,
                     'reviewed_at_unix':1000.},
         'allowed_sources':['KEYBOARD'],
         'checks':{'physical_cutoff':True,'command_loss_stop':True,'supervised_trial':True},
         'firmware_sha256':'b'*64,'hardware_sha256':'c'*64}
    return doc,context


def manual_gate(AuthorizationGate,key=b'K'*32,clock=None,wall=None):
    options={}
    if clock is not None:options['clock']=clock
    if wall is not None:options['wall']=wall
    gate=AuthorizationGate('MOCK_BOOT','a'*64,key,**options)
    gate.epoch_nonce='MOCK_EPOCH'
    gate.connection_epoch_nonce='MOCK_CONNECTION'
    return gate


def test_manual_template_requires_operator_to_fill_checks_and_source(module):
    template=module.review_template('MANUAL_SUPERVISED')
    assert template['operator']['approved'] is False
    assert template['checks']=={'physical_cutoff':False,'command_loss_stop':False,'supervised_trial':False}
    assert template['allowed_sources']==[]
    assert 'measurement_sequence' not in template['context']


def test_manual_issuer_receipt_is_accepted_for_keyboard_only_without_sonar(module,manual_review):
    from pi_esp32_bridge.commissioning_authorization import AuthorizationGate,sign_payload
    review,context=manual_review
    payload=module.review_payload(review,context,None,scope='MANUAL_SUPERVISED',now=1001.)
    assert payload=={
        'version':1,'scope':'MANUAL_SUPERVISED','operator':'MOCK_OPERATOR','context':context,
        'issued_at_unix':1001.,'expires_at_unix':1301.,'firmware_sha256':'b'*64,
        'hardware_sha256':'c'*64,'evidence_review_sha256':hashlib.sha256(module.canonical(review)).hexdigest(),
        'provenance':'LIVE_PHYSICAL_OPERATOR_REVIEW','commissioning_token_sha256':None,
        'operation_mode':'MAPPING_MANUAL','allowed_sources':['KEYBOARD'],
        'physical_checks':{'physical_cutoff':True,'command_loss_stop':True,'supervised_trial':True}}
    clock=[10.];wall=[1001.]
    gate=manual_gate(AuthorizationGate,b'K'*32,clock=lambda:clock[0],wall=lambda:wall[0])
    receipt=sign_payload(payload,b'K'*32)
    assert gate.accept(receipt,scope='MANUAL_SUPERVISED',stationary=True)
    assert gate.manual_permission('KEYBOARD')
    assert not gate.manual_permission('WEB') and not gate.manual_permission('NAV2')
    assert gate.manual_snapshot()['arm_action_sent'] is False
    assert gate.commissioned is False


@pytest.mark.parametrize('field',['host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce'])
def test_manual_issuer_rejects_context_not_matching_current_boot(module,manual_review,field):
    review,context=manual_review
    review['context'][field]='d'*64 if field=='source_sha256' else 'STALE_CONTEXT'
    with pytest.raises(ValueError,match='Current boot/source/epoch mismatch'):
        module.review_payload(review,context,None,scope='MANUAL_SUPERVISED',now=1001.)


@pytest.mark.parametrize('sources',[['NAV2'],[],['KEYBOARD','KEYBOARD']])
def test_manual_issuer_rejects_unpermitted_or_ambiguous_sources(module,manual_review,sources):
    review,context=manual_review;review['allowed_sources']=sources
    with pytest.raises(ValueError,match='Invalid/ambiguous allowed manual sources'):
        module.review_payload(review,context,None,scope='MANUAL_SUPERVISED',now=1001.)


@pytest.mark.parametrize('check',['physical_cutoff','command_loss_stop','supervised_trial'])
def test_manual_issuer_never_fills_missing_physical_operator_checks(module,manual_review,check):
    review,context=manual_review;review['checks'][check]=False
    with pytest.raises(ValueError,match='Missing operator physical verification'):
        module.review_payload(review,context,None,scope='MANUAL_SUPERVISED',now=1001.)


def test_manual_verifier_rejects_bad_signature_stale_context_replay_and_revoked_receipt(module,manual_review):
    from pi_esp32_bridge.commissioning_authorization import AuthorizationGate,sign_payload
    review,context=manual_review
    payload=module.review_payload(review,context,None,scope='MANUAL_SUPERVISED',now=1001.)
    clock=[10.];wall=[1001.]
    gate=manual_gate(AuthorizationGate,b'K'*32,clock=lambda:clock[0],wall=lambda:wall[0])
    receipt=sign_payload(payload,b'K'*32)
    bad_signature=dict(receipt,signature='0'*64)
    assert not gate.accept(bad_signature,scope='MANUAL_SUPERVISED',stationary=True)
    stale=dict(payload,context=dict(payload['context'],connection_epoch_nonce='OLD_CONNECTION'))
    assert not gate.accept(sign_payload(stale,b'K'*32),scope='MANUAL_SUPERVISED',stationary=True)
    assert gate.accept(receipt,scope='MANUAL_SUPERVISED',stationary=True)
    assert not gate.accept(receipt,scope='MANUAL_SUPERVISED',stationary=True)
    gate.revoke('TEST_ONLY operator revoke')
    assert not gate.manual_permission('KEYBOARD')
    assert not gate.accept(receipt,scope='MANUAL_SUPERVISED',stationary=True)


def test_manual_verifier_rejects_expired_receipt(module,manual_review):
    from pi_esp32_bridge.commissioning_authorization import AuthorizationGate,sign_payload
    review,context=manual_review
    payload=module.review_payload(review,context,None,scope='MANUAL_SUPERVISED',now=1001.)
    clock=[10.];wall=[1001.]
    gate=manual_gate(AuthorizationGate,b'K'*32,clock=lambda:clock[0],wall=lambda:wall[0])
    wall[0]=1301.
    assert not gate.accept(sign_payload(payload,b'K'*32),scope='MANUAL_SUPERVISED',stationary=True)


@pytest.mark.parametrize('field',['host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce'])
def test_manual_verifier_rejects_receipt_bound_to_old_runtime_context(module,manual_review,field):
    from pi_esp32_bridge.commissioning_authorization import AuthorizationGate,sign_payload
    review,context=manual_review
    payload=module.review_payload(review,context,None,scope='MANUAL_SUPERVISED',now=1001.)
    clock=[10.];wall=[1001.]
    gate=manual_gate(AuthorizationGate,b'K'*32,clock=lambda:clock[0],wall=lambda:wall[0])
    changed={'source_sha256':'d'*64}.get(field,'STALE_CONTEXT')
    setattr(gate,{'host_boot_id':'host_boot_id','source_sha256':'source_sha256',
                  'epoch_nonce':'epoch_nonce','connection_epoch_nonce':'connection_epoch_nonce'}[field],changed)
    assert not gate.accept(sign_payload(payload,b'K'*32),scope='MANUAL_SUPERVISED',stationary=True)


def test_manual_issuer_rejects_mux_key_path_or_hardlink(module,tmp_path):
    mux_key=tmp_path/'command_arbiter.key';mux_key.write_bytes(b'K'*32)
    alias=tmp_path/'operator.key';os.link(mux_key,alias)
    with pytest.raises(ValueError):module.ensure_distinct_operator_key(alias,mux_key)
    with pytest.raises(ValueError):module.ensure_distinct_operator_key(mux_key,mux_key)


def test_manual_cli_issues_private_receipt_only_after_named_operator_confirmation(module,manual_review,tmp_path):
    review,context=manual_review;review['operator']['reviewed_at_unix']=time.time()
    review_path=tmp_path/'manual_review.json';review_path.write_text(json.dumps(review))
    context_path=tmp_path/'context.json';context_path.write_text(json.dumps(context))
    key_path=tmp_path/'operator.key';key_path.write_bytes(b'K'*32);key_path.chmod(0o600)
    receipt_path=tmp_path/'manual_approval.json'
    common=['--review',str(review_path),'--context',str(context_path),'--scope','MANUAL_SUPERVISED',
            '--key',str(key_path),'--output',str(receipt_path)]
    with pytest.raises(SystemExit) as blocked:
        module.main(['--issue',*common])
    assert blocked.value.code==2
    assert not receipt_path.exists()
    assert module.main(['--issue',*common,'--operator-name','MOCK_OPERATOR','--operator-approval-confirmed'])==0
    assert receipt_path.stat().st_mode&0o777==0o600
    from pi_esp32_bridge.commissioning_authorization import AuthorizationGate
    receipt=json.loads(receipt_path.read_text())
    gate=manual_gate(AuthorizationGate,b'K'*32)
    assert gate.accept(receipt,scope='MANUAL_SUPERVISED',stationary=True)
