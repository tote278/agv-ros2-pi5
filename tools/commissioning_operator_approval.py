#!/usr/bin/env python3
"""Official operator receipt preparation; offline by default, never ARM/velocity.

Historical physical fault evidence is reused by hash plus explicit electronics
continuity review. Current boot readback, geometry/low-obstacle coverage and
stationary records still need actual operator evidence for commissioning scopes.
MANUAL_SUPERVISED separately requires named operator confirmation of the physical
cutoff, command-loss stop and supervised-trial checks; it does not require
ultrasonic commissioning. SHA cannot establish physical truth. Templates default
all checks false. --issue and --init-key require explicit named operator approval.
Test keys/records are MOCK ONLY. --interactive-manual is an operator-only terminal
flow: explicit confirmations, existing issuer, priority STOP and authorize service;
never ARM, select a source, publish velocity or renew approval automatically.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess
import sys
import time
import urllib.request
import yaml

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src/pi_esp32_bridge'))
from pi_esp32_bridge.commissioning_authorization import canonical, finite, read_private_file, sign_payload, SHA, MANUAL_STAGES, INITIAL_TRIAL_LIMITS, MAPPING_020_PROFILE, MAPPING_020_LIMITS
from pi_esp32_bridge.commissioning_authorization import LOCAL_MAPPING_PROFILE, LOCAL_MAPPING_LIMITS
from ultrasonic_commissioning_check import load_json

CHECKS = ('hardware_electronics_unchanged_since_baseline', 'all_three_channels_fail_closed_verified',
          'current_geometry_and_low_obstacle_coverage_verified', 'stop_latch_and_explicit_ack_verified',
          'current_boot_firmware_proof_verified')
MANUAL_CHECKS = ('physical_cutoff', 'command_loss_stop', 'supervised_trial')
SCOPES = ('ULTRASONIC_COMMISSIONING', 'MOTION_TEST', 'MANUAL_SUPERVISED')


def local_keyboard_session_payload(context, identity, session_id, ttl=300, now=None):
    """Capability for an API-authenticated foreground terminal, NOT physical review.

    Caller must have verified the signed LOCAL_KEYBOARD request and live TTY.
    No physical_checks/firmware acceptance/standstill claim is manufactured here.
    The Bridge still validates signature, binding, fixed limits and fresh STOP.
    """
    now=time.time() if now is None else now
    if not finite(now) or not 0<ttl<=300:raise ValueError('Bounded local session TTL required')
    return {'version':1,'scope':'LOCAL_KEYBOARD','provenance':'AUTHENTICATED_LOCAL_TERMINAL',
        'operator':'uid:'+str(identity['uid']),'context':dict(context),
        'issued_at_unix':now,'expires_at_unix':now+ttl,
        'identity':{k:identity[k] for k in ('uid','pid','start_ticks','tty')},
        'local_session_id':session_id,'operation_mode':'MAPPING_MANUAL','allowed_sources':['KEYBOARD'],
        'control_mode':'MANUAL_OPEN_LOOP','command_profile':LOCAL_MAPPING_PROFILE,'limits':dict(LOCAL_MAPPING_LIMITS)}
def web_session_payload(context, session_id, ttl=300, now=None):
    """Existing issuer: caller must authenticate PIN client and reserve ownership.

    No physical assertions, KEYBOARD identity or automatic ARM. TTL never renewed.
    """
    from pi_esp32_bridge.commissioning_authorization import WEB_SCOPE,WEB_PROFILE,WEB_LIMITS
    import re
    now=time.time() if now is None else now
    if (not finite(now) or not finite(ttl) or not 0<ttl<=300
            or not isinstance(session_id,str) or not re.fullmatch(r'[0-9a-f]{32}',session_id)):
        raise ValueError('Invalid WEB session or bounded TTL')
    return {'version':1,'scope':WEB_SCOPE,'provenance':'AUTHENTICATED_PIN_CLIENT','operator':'PIN_SESSION',
        'context':dict(context),'issued_at_unix':now,'expires_at_unix':now+ttl,
        'web_session_id':session_id,'operation_mode':'MAPPING_MANUAL','allowed_sources':['WEB'],
        'control_mode':'MANUAL_OPEN_LOOP','command_profile':WEB_PROFILE,'limits':dict(WEB_LIMITS)}

# Approved physical records are evidence only, NEVER reusable motion receipts.
NAV_REUSABLE_EVIDENCE = {
    'map_environment_verified': {
        'path':'/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/nav2_completion/operator_map_acceptance.txt',
        'sha256':'76778620f0cf98c452c92af5ee85e4fb9c19ff1ee67244f4ea59aa8ec5a9bced',
        'map_sha256':'023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec'},
    'physical_cutoff_verified': {
        'path':'/home/nhomtote/robot_ws/logs/manual_policy_20261018/local_keyboard_113555Z/approved_operator_review/review.json',
        'sha256':'fba7c892b4b04a065f53f4c2a64a8e7f99fc5f96af58e48ff444e898ad9d6b5a',
        'operator':'totet'}}


def navigation_reusable_evidence(context, operator=None):
    """Reuse pinned accepted facts, not nominal motion/idle ACK or old grants."""
    found={}
    for check,record in NAV_REUSABLE_EVIDENCE.items():
        try:
            path=Path(record['path'])
            if path.is_symlink() or not path.is_file():continue
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=record['sha256']:continue
            if check=='map_environment_verified':
                if context.get('map_sha256')!=record['map_sha256']:continue
            elif check=='physical_cutoff_verified':
                proof=json.loads(raw);named=proof.get('operator') or {}
                if (named.get('approved') is not True or named.get('scope')!='MANUAL_SUPERVISED'
                        or named.get('name')!=record['operator']
                        or operator is not None and operator!=record['operator']
                        or (proof.get('checks') or {}).get('physical_cutoff') is not True):continue
            else:continue
            found[check]={'path':str(path),'sha256':record['sha256']}
        except (OSError,ValueError,TypeError,KeyError):continue
    return found


def normalize_navigation_review(review, context):
    """Fill absent approved records; explicit rejection or supplied proof wins."""
    if not isinstance(review,dict):return review
    if any(not isinstance(review.get(k) or {},dict) for k in ('checks','evidence_files')):
        raise ValueError('Navigation checks/evidence must be objects')
    result=dict(review);checks=dict(review.get('checks') or {});proofs=dict(review.get('evidence_files') or {})
    for key,record in navigation_reusable_evidence(context,review.get('operator')).items():
        if key not in checks and key not in proofs:
            checks[key]=True;proofs[key]=record
        elif checks.get(key) is True and key not in proofs:proofs[key]=record
    result.update(checks=checks,evidence_files=proofs)
    return result


NAV_FUNCTIONAL_STOP_POLICY = 'NAV2_010_FUNCTIONAL_STOP_20261024'


def validate_navigation_functional_stop(review):
    """Operator-requested .10 policy revision; no signature or physical inference.

    The reviewer still attests STOP under load. Require the observed operator,
    original video and telemetry artifacts, all hash-bound through the reviewed
    STOP document. Numeric braking measurements are not required for this policy.
    This does not apply to .20 profiles or alter runtime motion interlocks.
    """
    if review.get('acceptance_policy') != NAV_FUNCTIONAL_STOP_POLICY:
        raise ValueError('Current NAV2 .10 STOP acceptance policy required')
    record = (review.get('evidence_files') or {}).get('stop_under_load_verified') or {}
    path = Path(record.get('path', ''))
    if not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise ValueError('Bounded functional STOP evidence document required')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != record.get('sha256'):
        raise ValueError('Functional STOP evidence SHA mismatch')
    try:
        document = json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise ValueError('Functional STOP evidence must be JSON') from error
    if (not isinstance(document, dict)
            or document.get('policy_id') != NAV_FUNCTIONAL_STOP_POLICY
            or document.get('command_profile') != 'NAV2_EXISTING_V1'
            or not isinstance(document.get('operator'), str)
            or document['operator'].strip().casefold() != review['operator'].strip().casefold()
            or document.get('functional_stop_observed') is not True
            or not isinstance(document.get('limitations'), str)
            or not document['limitations'].strip()):
        raise ValueError('Functional STOP operator/profile/observation/limitations invalid')
    artifacts = document.get('artifacts')
    if not isinstance(artifacts, dict):
        raise ValueError('Functional STOP artifacts required')
    for kind in ('operator_confirmation', 'video', 'telemetry'):
        item = artifacts.get(kind)
        if not isinstance(item, dict) or not isinstance(item.get('path'), str):
            raise ValueError('Functional STOP artifact missing: ' + kind)
        artifact = Path(item['path'])
        if (not artifact.is_absolute() or not artifact.is_file()
                or not isinstance(item.get('sha256'), str)
                or not SHA.fullmatch(item['sha256'])):
            raise ValueError('Functional STOP artifact invalid: ' + kind)
        digest = hashlib.sha256()
        with artifact.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(chunk)
        if digest.hexdigest() != item['sha256']:
            raise ValueError('Functional STOP artifact SHA mismatch: ' + kind)


def navigation_review_payload(review, context, now=None, scope='NAVIGATION_SUPERVISED'):
    """Named operator evidence, never synthesized from telemetry frequency."""
    from pi_esp32_bridge.commissioning_authorization import NAV_SCOPE,NAV_PROFILE,NAV_PROFILES,NAV_CHECKS,WEB_SCOPE,WEB_020_PROFILE,WEB_PROFILES,WEB_020_CHECKS
    web=scope==WEB_SCOPE
    if not web:review=normalize_navigation_review(review,context)
    checks=WEB_020_CHECKS if web else NAV_CHECKS
    profiles={WEB_020_PROFILE:WEB_PROFILES[WEB_020_PROFILE]} if web else NAV_PROFILES
    profile=review.get('command_profile',WEB_020_PROFILE if web else NAV_PROFILE) if isinstance(review,dict) else None
    if profile not in profiles:raise ValueError('Unknown signed profile')
    if profile=='NAV2_020_V2':checks=checks+('speed_020_verified',)
    if profile in ('NAV2_020_V2','WEB_MAPPING_020_V1'):
        measured=review.get('measurements') or {}
        if not all(finite(measured.get(k)) for k in ('tested_forward_m_s','stop_time_s','stop_distance_m','free_clearance_m')):
            raise ValueError('Actual speed/STOP/clearance measurements required for020 profile')
        if not (measured['tested_forward_m_s']>=.20 and measured['stop_time_s']>0 and 0<measured['stop_distance_m']<measured['free_clearance_m']):
            raise ValueError('Speed020 under-load acceptance not satisfied')
    session_key='web_session_id' if web else 'navigation_session_id'
    now=time.time() if now is None else now
    if not isinstance(review,dict) or not isinstance(review.get('operator'),str) or not review['operator'].strip():raise ValueError('Named navigation operator required')
    if any((review.get('checks') or {}).get(k) is not True for k in checks):raise ValueError('Navigation physical/odometry checks PENDING')
    proofs=review.get('evidence_files') or {}
    for key in checks:
        record=proofs.get(key) or {};path=Path(record.get('path',''))
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=record.get('sha256'):raise ValueError('Missing/mismatched evidence file: '+key)
    if not web and profile == NAV_PROFILE:
        validate_navigation_functional_stop(review)
    ttl=review.get('ttl_sec',120)
    if not finite(ttl) or not 0<ttl<=300:raise ValueError('Navigation TTL must be 1..300s')
    for k,n in [(session_key,32),('client_sha256',64),('map_sha256',64)]:
        value=context.get(k)
        if not isinstance(value,str) or len(value)!=n or any(x not in '0123456789abcdef' for x in value):raise ValueError('Current navigation session/map context required')
    return {'version':1,'scope':scope,'operator':review['operator'],'context':dict(context['context']),
        'issued_at_unix':now,'expires_at_unix':now+ttl,'operation_mode':'MAPPING_MANUAL' if web else 'NAVIGATION_AUTO','allowed_sources':['WEB'] if web else ['NAV2'],
        'control_mode':'MANUAL_OPEN_LOOP' if web else 'NAVIGATION_SUPERVISED','command_profile':profile,'limits':dict(profiles[profile]),
        **{k:context[k] for k in (session_key,'client_sha256','map_sha256')},
        'evidence_sha256':hashlib.sha256(canonical(review)).hexdigest(),'acceptance':{k:True for k in checks}}


REFS = ('firmware_image','current_boot_readback','baseline_left','baseline_center','baseline_right',
        'current_geometry','current_stationary_status')


def context_from(document):
    if 'recording' in document:document=document['recording']
    if 'status_records' in document:document=document['status_records'][-1]['status']
    if 'commissioning' in document:document=document['commissioning']['context']
    return document


def review_payload(review, current_context, root, *, scope, now=None):
    now=time.time() if now is None else now
    def require(condition,message):
        if not condition:raise ValueError(message)
    try:
        require(isinstance(review,dict) and type(review['version']) is int and review['version']==1,'Review schema1 required')
        require(review['provenance']=='LIVE_RECORDED_PHYSICAL','Physical operator review required')
        operator=review['operator']
        require(operator['approved'] is True and operator['motor_power_off_confirmed'] is True
                and operator['arm_false_confirmed'] is True,'Explicit operator approval/motorOFF/ARMfalse required')
        require(scope in SCOPES and operator['scope']==scope,'Approval scope mismatch')
        require(isinstance(operator['name'],str) and 0<len(operator['name'].strip())<=128,'Named operator required')
        stamp=operator['reviewed_at_unix']
        require(finite(now) and finite(stamp) and -5<=now-stamp<=1800,'Current review must be within30minutes')
        context=review['context']
        for key in ('host_boot_id','epoch_nonce','connection_epoch_nonce','source_sha256'):
            require(isinstance(context[key],str) and context[key] not in ('','UNVERIFIED','UNAVAILABLE')
                    and len(context[key])<=128 and context[key]==current_context[key],'Current boot/source/epoch mismatch: '+key)
        require(bool(SHA.fullmatch(context['source_sha256'])),'Invalid source SHA')
        if scope=='MANUAL_SUPERVISED':
            checks=review['checks']
            stage = review.get('acceptance_stage', 'FULL_ACCEPTANCE')
            require(isinstance(stage, str) and stage in MANUAL_STAGES, 'Unknown manual acceptance stage')
            profile = review.get('command_profile')
            control_mode = review.get('control_mode')
            require(control_mode in (None, 'MANUAL_OPEN_LOOP'), 'Unknown manual control mode')
            require(profile is None or profile == MAPPING_020_PROFILE,
                    'Unknown proposed command profile')
            for check in MANUAL_CHECKS:
                expected = False if stage == 'INITIAL_TRIAL' and check == 'command_loss_stop' else True
                require(isinstance(checks,dict) and checks.get(check) is expected,
                        'Missing operator physical verification: '+check)
            sources=review['allowed_sources']
            require(isinstance(sources,list) and 1<=len(sources)<=2
                    and all(isinstance(source,str) and source in ('WEB','KEYBOARD') for source in sources)
                    and len(set(sources))==len(sources),'Invalid/ambiguous allowed manual sources')
            if stage == 'INITIAL_TRIAL':
                require(sources==['KEYBOARD'], 'Initial trial is KEYBOARD only')
            if profile == MAPPING_020_PROFILE:
                require(sources==['KEYBOARD'], 'Mapping020 proposal is KEYBOARD only')
            if control_mode == 'MANUAL_OPEN_LOOP':
                require(profile == MAPPING_020_PROFILE,
                        'Open loop requires explicit Mapping020 profile and acceptance stage')
                require(checks.get('stationary_observed') is True
                        and checks.get('odometry_untrusted_accepted') is True,
                        'Direct operator stationary observation and untrusted odometry acceptance required')
                observed = review.get('stationary_observed_at_unix')
                require(finite(observed) and 0 <= now-observed <= 30,
                        'Direct stationary observation must be within30seconds')
            firmware_sha=review['firmware_sha256'];hardware_sha=review['hardware_sha256']
            require(isinstance(firmware_sha,str) and SHA.fullmatch(firmware_sha)
                    and isinstance(hardware_sha,str) and SHA.fullmatch(hardware_sha),
                    'Current firmware and hardware evidence SHA256 required')
            payload = {'version':1,'scope':scope,'operator':operator['name'].strip(),'context':dict(context),
                    'issued_at_unix':now,'expires_at_unix':now+(60 if stage=='INITIAL_TRIAL' else 300),
                    'firmware_sha256':firmware_sha,'hardware_sha256':hardware_sha,
                    'evidence_review_sha256':hashlib.sha256(canonical(review)).hexdigest(),
                    'provenance':'LIVE_PHYSICAL_OPERATOR_REVIEW','commissioning_token_sha256':None,
                    'operation_mode':'MAPPING_MANUAL','allowed_sources':list(sources),
                    'physical_checks':{check:checks[check] for check in MANUAL_CHECKS}}
            if stage == 'INITIAL_TRIAL':
                payload.update(acceptance_stage=stage,limits=dict(INITIAL_TRIAL_LIMITS))
            if profile == MAPPING_020_PROFILE:
                payload.update(acceptance_stage=stage,command_profile=profile,limits=dict(MAPPING_020_LIMITS))
            if control_mode == 'MANUAL_OPEN_LOOP':
                payload.update(control_mode=control_mode,stationary_observed_at_unix=observed)
                payload['physical_checks'].update(stationary_observed=True,odometry_untrusted_accepted=True)
            return payload
        require(type(context['measurement_sequence']) is int and 0<=context['measurement_sequence']<=65535
                and type(context['esp32_uptime_ms']) is int and 0<=context['esp32_uptime_ms']<=0xffffffff,'Current UST anchor required')
        for check in CHECKS:require(review['checks'][check] is True,'Missing physical verification: '+check)
        refs=review['artifacts'];require(isinstance(refs,dict) and len(refs)<=32,'Bounded artifacts required')
        required=REFS+('current_motion_acceptance',) if scope=='MOTION_TEST' else REFS
        base=Path(root).resolve(strict=True);total=0;observed={};file_identity={}
        for name in required:
            item=refs[name];relative=Path(item['path'])
            require(not relative.is_absolute() and '..' not in relative.parts,'Relative artifact within evidence root required')
            path=base/relative
            require(not any(part.is_symlink() for part in (path,*path.parents) if part!=base),'Artifact symlinks forbidden')
            require(path.resolve().is_relative_to(base),'Artifact outside evidence root')
            fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|getattr(os,'O_NOFOLLOW',0))
            with os.fdopen(fd,'rb') as stream:
                info=os.fstat(stream.fileno());require(stat.S_ISREG(info.st_mode) and info.st_size<=4*1024*1024,'Bounded regular artifact required')
                file_identity[name]=(info.st_dev,info.st_ino)
                raw=stream.read(4*1024*1024+1)
            total+=len(raw);require(len(raw)<=4*1024*1024 and total<=16*1024*1024,'Evidence bytes exceed bounds')
            observed[name]=hashlib.sha256(raw).hexdigest()
            require(observed[name]==item['sha256'],'Changed artifact: '+name)
            historical=name.startswith('baseline_') or name=='firmware_image'
            require(item['provenance']==('HISTORICAL_PHYSICAL' if historical else 'CURRENT_BOOT_PHYSICAL'),'Artifact physical provenance: '+name)
            if not historical:
                proof_nonce = context['connection_epoch_nonce'] if name in ('current_boot_readback','current_geometry') else context['epoch_nonce']
                require(item['epoch_nonce']==proof_nonce,'Artifact current epoch: '+name)
        require(file_identity['firmware_image']!=file_identity['current_boot_readback'],
                'Readback must be a separate file from disk image, including aliases/hardlinks')
        require(observed['firmware_image']==observed['current_boot_readback']==review['firmware_sha256'],'Current application readback/image hash mismatch')
        require(observed['current_geometry']==review['hardware_sha256'],'Hardware geometry review hash mismatch')
        comm_digest=None
        if scope=='MOTION_TEST':
            require(review['checks']['motion_safety_conditions_accepted'] is True,'Separate motion safety acceptance required; unresolved/deferred conditions block it')
            comm_digest=review['commissioning_token_sha256']
            require(isinstance(comm_digest,str) and SHA.fullmatch(comm_digest),'Accepted commissioning payload SHA required')
        return {'version':1,'scope':scope,'operator':operator['name'].strip(),'context':dict(context),
                'issued_at_unix':now,'expires_at_unix':now+300,
                'firmware_sha256':review['firmware_sha256'],'hardware_sha256':review['hardware_sha256'],
                'evidence_review_sha256':hashlib.sha256(canonical(review)).hexdigest(),
                'provenance':'LIVE_PHYSICAL_OPERATOR_REVIEW','commissioning_token_sha256':comm_digest}
    except (KeyError,TypeError,AttributeError,IndexError,OverflowError) as error:
        raise ValueError('Incomplete/invalid operator evidence') from error


def write_private_new(path,raw):
    path=Path(path)
    parent=path.parent.resolve(strict=True)
    info=parent.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.geteuid() or stat.S_IMODE(info.st_mode)&0o077:
        raise ValueError('Receipt parent must be a private directory owned by this UID')
    fd=os.open(parent/path.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw)


def configured_mux_key_path():
    config_path=Path(__file__).resolve().parents[1]/'mobile_app/config/control_center.yaml'
    try:
        config=yaml.safe_load(config_path.read_text())
        value=config['command_arbiter']['operator_key_path']
        if not isinstance(value,str) or not value.strip():raise ValueError
        return Path(value).expanduser()
    except (OSError,UnicodeError,KeyError,TypeError,ValueError,yaml.YAMLError) as error:
        raise ValueError('Cannot determine configured MUX operator-key path') from error


def ensure_distinct_operator_key(operator_key_path,mux_key_path):
    operator=Path(operator_key_path).expanduser().absolute()
    mux=Path(mux_key_path).expanduser().absolute()
    if operator==mux:
        raise ValueError('Operator key must be separate from the MUX operator key')
    try:
        if os.path.samefile(operator,mux):
            raise ValueError('Operator key must not alias the MUX operator key')
    except FileNotFoundError:
        pass


def review_template(scope='ULTRASONIC_COMMISSIONING', acceptance_stage='FULL_ACCEPTANCE'):
    if acceptance_stage not in MANUAL_STAGES or scope!='MANUAL_SUPERVISED' and acceptance_stage!='FULL_ACCEPTANCE':
        raise ValueError('Invalid acceptance stage/scope')
    if scope=='MANUAL_SUPERVISED':
        template = {'version':1,'provenance':'UNVERIFIED',
                'context':{'host_boot_id':'UNVERIFIED','source_sha256':'UNVERIFIED',
                           'epoch_nonce':'UNVERIFIED','connection_epoch_nonce':'UNVERIFIED'},
                'operator':{'name':None,'approved':False,'scope':scope,
                            'motor_power_off_confirmed':False,'arm_false_confirmed':False,
                            'reviewed_at_unix':None},
                'allowed_sources':[],
                'checks':{check:False for check in MANUAL_CHECKS},
                'firmware_sha256':None,'hardware_sha256':None}
        if acceptance_stage == 'INITIAL_TRIAL':
            template.update(acceptance_stage=acceptance_stage,allowed_sources=['KEYBOARD'])
        return template
    context={'host_boot_id':'UNVERIFIED','epoch_nonce':'UNVERIFIED','connection_epoch_nonce':'UNVERIFIED','source_sha256':'UNVERIFIED',
             'measurement_sequence':None,'esp32_uptime_ms':None}
    return {'version':1,'provenance':'UNVERIFIED','context':context,
            'operator':{'name':None,'approved':False,'scope':'ULTRASONIC_COMMISSIONING',
                        'motor_power_off_confirmed':False,'arm_false_confirmed':False,'reviewed_at_unix':None},
            'checks':{k:False for k in (*CHECKS,'motion_safety_conditions_accepted')},
            'firmware_sha256':None,'hardware_sha256':None,'commissioning_token_sha256':None,
            'artifacts':{name:{'path':None,'sha256':None,'provenance':'UNVERIFIED','epoch_nonce':None}
                         for name in (*REFS,'current_motion_acceptance')}}


def interactive_manual():
    """Operator runs this in the foreground; reuse the official signer/verifier."""
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError('Interactive approval requires an operator foreground terminal')
    if os.environ.get('ROS_DOMAIN_ID') != '7':
        raise ValueError('Source agv_env.sh first; expected ROS_DOMAIN_ID=7')
    root=Path(__file__).resolve().parents[1]
    key=Path.home()/'.config/totet/ultrasonic_commissioning/operator.key'
    output=key.parent/'motion_approval.json'

    def status(require_settled=True):
        with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=3) as response:
            raw=response.read(1024*1024+1)
        if len(raw)>1024*1024:raise ValueError('API status exceeds bound')
        value=json.loads(raw)
        safety=value['robot_safety'];robot=safety['status']
        mux=value['control']['command_mux']
        if not (value['mode']=='MAPPING' and value['ros_ready'] is True
                and value['control']['commands_enabled'] is True
                and value['control']['armed'] is False and mux['armed'] is False
                and mux['last_output']==[0.,0.] and mux['available'] is True
                and mux['graph_errors']==[] and safety['fresh'] is True
                and robot['ultrasonic_role']=='OPTIONAL_TELEMETRY'
                and robot['core_telemetry_fresh'] is True
                and robot['uart']['command_protocol']=='R1'
                and (not require_settled or robot['uart']['stop_confirmation_pending'] is False)
                and robot['command_boundary']=={'require_arbiter':True,'owner_fault':False}
                and robot['context']['host_boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip()):
            raise ValueError('Need current MAPPING/core R1/strict sole-owner/zero output/ARM=false')
        if robot['manual_approval']['authorized'] is True:
            raise ValueError('Approval already active; select KEYBOARD in Web/PIN, no re-signing required')
        return robot

    status()  # Never prompt or stop a currently armed/active motion session.
    ensure_distinct_operator_key(key,configured_mux_key_path())
    if len(read_private_file(key,32))!=32:raise ValueError('Existing operator key must be32bytes')
    draft=root/'logs/manual_policy_20261018/manual_open_loop_deploy_095954Z/REVIEW_MANUAL_OPEN_LOOP_NOT_APPROVED.json'
    review=load_json(draft)
    flash=root/'logs/manual_policy_20261017/mapping020_deploy_20261017T180602Z'
    manifest=load_json(flash/'artifact_manifest.json')
    deployment=load_json(flash/'deployment_result.json')
    image=root/manifest['application_bin']
    hardware=root/'logs/manual_policy_20261017/approval_ready_20261017T160159Z/hardware_identity_evidence.json'
    if not (deployment.get('FLASH_APPLICATION_ONLY')=='PASS'
            and hashlib.sha256(image.read_bytes()).hexdigest()==manifest['application_sha256']
            ==deployment['firmware_application_sha256']==review['firmware_sha256']
            and hashlib.sha256(hardware.read_bytes()).hexdigest()==review['hardware_sha256']):
        raise ValueError('Existing approved firmware/hardware identity evidence changed')
    print('\nMANUAL_OPEN_LOOP / MAPPING_020_V1 / KEYBOARD / INITIAL_TRIAL 60s')
    print('Giới hạn +0.20 / -0.03 m/s; quay ±0.05 rad/s; bắt đầu0.03.')
    print('Tái dùng identity firmware/hardware đã lưu; không chứng nhận tốc độ/quãng dừng thật.')
    print('Không ARM/chọn nguồn tự động. Nhấn Enter hoặc Ctrl+C để hủy; không sửa JSON.')

    def confirm(message):
        if input(message+' [gõ CO để xác nhận]: ').strip()!='CO':
            raise ValueError('Operator did not confirm; no receipt issued')

    confirm('Nguồn MOTOR hiện OFF và robot DISARMED')
    confirm('STOP/cutoff motor độc lập đã kiểm chứng, sẵn sàng sử dụng')
    confirm('Operator trực tiếp giám sát, đường thử trống, thử giới hạn và tự giữ quyền lái')
    confirm('Chấp nhận encoder DEFERRED và odometry UNTRUSTED, chưa dùng để chứng nhận map')
    print('command_loss_stop vẫn FALSE: chưa khai nghiệm thu dừng dưới tải.')
    confirm('Tôi là totet, đồng ý ký INITIAL_TRIAL cho những xác nhận thực tế trên')
    confirm('ĐANG quan sát robot thực sự đứng yên; xác nhận trực tiếp để ký ngay')
    observed=time.time()
    before_stop=status()
    previous_ack=before_stop['stop_transaction'].get('last_stop_ack_mono')
    # Existing sole MUX handles STOP; do not revoke/change Bridge approval epoch.
    stop=subprocess.run(['ros2','topic','pub','--once','/command/stop','std_msgs/msg/Bool','{data: true}'],
                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=12)
    if stop.returncode:raise ValueError('Priority STOP command failed; no signing')
    deadline=time.monotonic()+3
    while True:
        robot=status(require_settled=False);tx=robot['stop_transaction'];now=time.monotonic()
        sent,ack=tx.get('last_stop_sent_mono'),tx.get('last_stop_ack_mono')
        if (robot['uart']['stop_confirmation_pending'] is False
                and finite(sent) and finite(ack) and 0<sent<=ack<=now and now-ack<=5
                and (not finite(previous_ack) or ack>previous_ack)):break
        if now>=deadline:raise ValueError('Fresh UART STOP ACK not confirmed; no signing')
        time.sleep(.1)
    review.update(provenance='LIVE_RECORDED_PHYSICAL',context=robot['context'],
                  acceptance_stage='INITIAL_TRIAL',control_mode='MANUAL_OPEN_LOOP',
                  command_profile=MAPPING_020_PROFILE,allowed_sources=['KEYBOARD'],
                  stationary_observed_at_unix=observed)
    review['operator'].update(name='totet',approved=True,scope='MANUAL_SUPERVISED',
        motor_power_off_confirmed=True,arm_false_confirmed=True,reviewed_at_unix=observed)
    review['checks'].update(physical_cutoff=True,supervised_trial=True,stationary_observed=True,
                           odometry_untrusted_accepted=True,command_loss_stop=False)
    # Same existing verifier preflight; no separate authorization policy.
    review_payload(review,robot['context'],None,scope='MANUAL_SUPERVISED')
    folder=key.parent/('operator_review_'+time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'_'+secrets.token_hex(4))
    folder.mkdir(mode=0o700)
    review_path=folder/'review.json';context_path=folder/'context.json'
    write_private_new(review_path,canonical(review)+b'\n')
    write_private_new(context_path,canonical(robot['context'])+b'\n')
    # Preserve an expired/revoked receipt, never overwrite or delete its history.
    if output.exists() or output.is_symlink():
        read_private_file(output,16384)  # Refuse aliases, unsafe permissions/types.
        output.rename(folder/'previous_motion_approval.json')
    code=main(['--issue','--scope','MANUAL_SUPERVISED','--acceptance-stage','INITIAL_TRIAL',
        '--command-profile',MAPPING_020_PROFILE,'--control-mode','MANUAL_OPEN_LOOP',
        '--review',str(review_path),'--context',str(context_path),'--key',str(key),
        '--output',str(output),'--operator-name','totet','--operator-approval-confirmed'])
    if code:raise ValueError('Official issuer failed; do not ARM')
    load=subprocess.run(['ros2','service','call','/robot/authorize_motion','std_srvs/srv/Trigger','{}'],
                        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=12)
    # Status after load must be checked separately (status() intentionally rejects active grants).
    deadline=time.monotonic()+2
    while True:
        with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=3) as response:
            current=json.loads(response.read(1024*1024))
        grant=current['robot_safety']['status']['manual_approval']
        if grant.get('authorized') is True or time.monotonic()>=deadline:break
        time.sleep(.1)
    if not (load.returncode==0 and grant.get('authorized') is True
            and grant.get('control_mode')=='MANUAL_OPEN_LOOP'
            and grant.get('command_profile')==MAPPING_020_PROFILE
            and current['robot_safety']['fresh'] is True
            and current['robot_safety']['status']['context']==robot['context']
            and current['control']['armed'] is False):
        print(load.stdout[-1800:])
        raise ValueError('Bridge did not accept manual approval; inspect reason above, do not ARM')
    print('MANUAL APPROVAL ACCEPTED; ARM vẫn FALSE. TTL60s, không tự gia hạn.')
    print('Giữ Web/PIN heartbeat → chọn KEYBOARD — STOP TRƯỚC → operator tự ARM khi gate PASS.')
    print('Keyboard đã mở; i tiến, +/=w tăng, -x giảm, k/Space STOP, Ctrl+C thoát.')
    return 0


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--template',action='store_true');p.add_argument('--init-key',action='store_true')
    p.add_argument('--issue',action='store_true');p.add_argument('--key',type=Path)
    p.add_argument('--review',type=Path);p.add_argument('--context',type=Path)
    p.add_argument('--artifacts-root',type=Path);p.add_argument('--output',type=Path)
    p.add_argument('--scope',choices=tuple(SCOPES)+('NAVIGATION_SUPERVISED','WEB_MANUAL_SESSION'),default='ULTRASONIC_COMMISSIONING')
    p.add_argument('--acceptance-stage',choices=MANUAL_STAGES)
    p.add_argument('--command-profile',choices=(MAPPING_020_PROFILE,))
    p.add_argument('--control-mode',choices=('MANUAL_OPEN_LOOP',))
    p.add_argument('--operator-name');p.add_argument('--operator-approval-confirmed',action='store_true')
    p.add_argument('--interactive-manual',action='store_true',help='Operator terminal confirmations, official signing/load; never ARM')
    args=p.parse_args(argv)
    try:
        if args.scope in ('NAVIGATION_SUPERVISED','WEB_MANUAL_SESSION'):
            from pi_esp32_bridge.commissioning_authorization import NAV_CHECKS,WEB_020_CHECKS
            checks=WEB_020_CHECKS if args.scope=='WEB_MANUAL_SESSION' else NAV_CHECKS
            if args.template:
                template={'operator':None,'ttl_sec':120,'command_profile':'WEB_MAPPING_020_V1' if args.scope=='WEB_MANUAL_SESSION' else 'NAV2_EXISTING_V1','checks':{k:False for k in checks},
                    'evidence_files':{k:{'path':None,'sha256':None} for k in checks}}
                if args.scope=='WEB_MANUAL_SESSION':template['measurements']={k:None for k in ('tested_forward_m_s','stop_time_s','stop_distance_m','free_clearance_m')}
                if args.scope=='NAVIGATION_SUPERVISED':template['acceptance_policy']=NAV_FUNCTIONAL_STOP_POLICY
                print(json.dumps(template,indent=2));return 0
            if not args.review or not args.context:raise ValueError('Navigation review and API current context required')
            payload=navigation_review_payload(load_json(args.review),load_json(args.context),scope=args.scope)
            if not args.issue:print('NAVIGATION_REVIEW_VALID; not signed/loaded/ARM');return 0
            if not args.key or not args.output or not args.operator_approval_confirmed or args.operator_name!=payload['operator']:raise ValueError('Explicit named navigation approval required')
            ensure_distinct_operator_key(args.key,configured_mux_key_path())
            write_private_new(args.output,canonical(sign_payload(payload,read_private_file(args.key,32)))+b'\n')
            print('Navigation receipt signed offline; no load/ARM/motion');return 0
        if args.interactive_manual:
            if any((args.issue,args.init_key,args.template,args.review,args.context,args.key,args.output,
                    args.operator_approval_confirmed,args.operator_name,args.control_mode,args.command_profile,args.acceptance_stage,args.artifacts_root)):
                raise ValueError('Use --interactive-manual by itself')
            return interactive_manual()
        if args.template:
            if args.init_key or args.issue:raise ValueError('Choose one action')
            template = review_template(args.scope,args.acceptance_stage or 'FULL_ACCEPTANCE')
            if args.command_profile:
                if args.scope != 'MANUAL_SUPERVISED':
                    raise ValueError('Proposal template requires MANUAL_SUPERVISED')
                template['command_profile'] = args.command_profile
            if args.control_mode:
                if args.scope!='MANUAL_SUPERVISED' or args.acceptance_stage not in MANUAL_STAGES or args.command_profile!=MAPPING_020_PROFILE:
                    raise ValueError('Open loop template requires Mapping020 and explicit acceptance stage')
                template.update(control_mode=args.control_mode,stationary_observed_at_unix=None)
                template['checks'].update(stationary_observed=False,odometry_untrusted_accepted=False)
            print(json.dumps(template,indent=2));return 0
        if args.init_key:
            if args.issue or not args.key or not args.operator_name or not args.operator_approval_confirmed:
                raise ValueError('Key provision requires explicit named operator approval')
            ensure_distinct_operator_key(args.key,configured_mux_key_path())
            write_private_new(args.key,secrets.token_bytes(32));print('Private operator key created; no robot permission granted');return 0
        if not args.review or not args.context or (args.scope!='MANUAL_SUPERVISED' and not args.artifacts_root):
            raise ValueError('Provide review/context and scope-required artifacts-root, or use --template')
        review=load_json(args.review);context=context_from(load_json(args.context))
        if args.acceptance_stage is not None and review.get('acceptance_stage','FULL_ACCEPTANCE')!=args.acceptance_stage:
            raise ValueError('Acceptance stage does not match operator review')
        if args.command_profile is not None and review.get('command_profile') != args.command_profile:
            raise ValueError('Command profile does not match operator review')
        if args.control_mode is not None and review.get('control_mode') != args.control_mode:
            raise ValueError('Control mode does not match operator review')
        payload=review_payload(review,context,args.artifacts_root,scope=args.scope)
        if not args.issue:
            print(json.dumps({'decision':'READY_FOR_NAMED_OPERATOR_SIGNING','grants':{'hardware_verified':False,'arm':False,'motion':False},
                              'scope':args.scope,'evidence_review_sha256':payload['evidence_review_sha256']}));return 0
        if not args.key or not args.output or not args.operator_approval_confirmed or args.operator_name!=payload['operator']:
            raise ValueError('Signing needs explicit matching operator approval/key/new output')
        ensure_distinct_operator_key(args.key,configured_mux_key_path())
        receipt=sign_payload(payload,read_private_file(args.key,32))
        write_private_new(args.output,canonical(receipt)+b'\n')
        print('Private signed receipt created; no ROS service or robot action performed');return 0
    except (OSError,ValueError,TypeError,RecursionError,KeyError,EOFError,subprocess.SubprocessError) as error:
        p.exit(2,'APPROVAL_BLOCKED: '+str(error)[:200]+'\n')


if __name__=='__main__':raise SystemExit(main())
