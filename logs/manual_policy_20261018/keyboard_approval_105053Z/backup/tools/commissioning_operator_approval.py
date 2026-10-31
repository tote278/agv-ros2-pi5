#!/usr/bin/env python3
"""Offline operator receipt preparation. No ROS, serial, ARM or robot commands.

Historical physical fault evidence is reused by hash plus explicit electronics
continuity review. Current boot readback, geometry/low-obstacle coverage and
stationary records still need actual operator evidence for commissioning scopes.
MANUAL_SUPERVISED separately requires named operator confirmation of the physical
cutoff, command-loss stop and supervised-trial checks; it does not require
ultrasonic commissioning. SHA cannot establish physical truth. Templates default
all checks false. --issue and --init-key require explicit named operator approval.
Test keys/records are MOCK ONLY.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import sys
import time
import yaml

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src/pi_esp32_bridge'))
from pi_esp32_bridge.commissioning_authorization import canonical, finite, read_private_file, sign_payload, SHA, MANUAL_STAGES, INITIAL_TRIAL_LIMITS, MAPPING_020_PROFILE, MAPPING_020_LIMITS
from ultrasonic_commissioning_check import load_json

CHECKS = ('hardware_electronics_unchanged_since_baseline', 'all_three_channels_fail_closed_verified',
          'current_geometry_and_low_obstacle_coverage_verified', 'stop_latch_and_explicit_ack_verified',
          'current_boot_firmware_proof_verified')
MANUAL_CHECKS = ('physical_cutoff', 'command_loss_stop', 'supervised_trial')
SCOPES = ('ULTRASONIC_COMMISSIONING', 'MOTION_TEST', 'MANUAL_SUPERVISED')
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


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--template',action='store_true');p.add_argument('--init-key',action='store_true')
    p.add_argument('--issue',action='store_true');p.add_argument('--key',type=Path)
    p.add_argument('--review',type=Path);p.add_argument('--context',type=Path)
    p.add_argument('--artifacts-root',type=Path);p.add_argument('--output',type=Path)
    p.add_argument('--scope',choices=SCOPES,default='ULTRASONIC_COMMISSIONING')
    p.add_argument('--acceptance-stage',choices=MANUAL_STAGES)
    p.add_argument('--command-profile',choices=(MAPPING_020_PROFILE,))
    p.add_argument('--control-mode',choices=('MANUAL_OPEN_LOOP',))
    p.add_argument('--operator-name');p.add_argument('--operator-approval-confirmed',action='store_true')
    args=p.parse_args(argv)
    try:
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
    except (OSError,ValueError,TypeError,RecursionError) as error:
        p.exit(2,'APPROVAL_BLOCKED: '+str(error)[:200]+'\n')


if __name__=='__main__':raise SystemExit(main())
