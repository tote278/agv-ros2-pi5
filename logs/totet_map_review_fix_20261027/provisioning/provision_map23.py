#!/usr/bin/env python3
"""Operator-run trusted-local catalog update. GET-only HTTP; no ROS or signing.

Default/--check is read-only for production. --apply and --rollback require a
foreground interactive terminal. No --yes, stdin pipe, PIN or motion API exists.
"""
import argparse
import copy
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import getpass
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
import urllib.request
import yaml

sys.dont_write_bytecode = True
ROOT = Path('/home/nhomtote/robot_ws')
OUT = ROOT/'logs/totet_map_review_fix_20261027/provisioning'
MAP_REL = Path('maps/final_navigation/totet_ekf_test_20261023_081441.yaml')
MAP_SHA = '2a95d2dd853949e73cb408718a20b8f17e074f89ef5628e43a4b9c4e1b1b3106'
NODES = ('map_server','amcl','planner_server','controller_server','behavior_server',
         'bt_navigator','smoother_server','velocity_smoother')
APPLY_PHRASE = 'TOTET XAC NHAN MAP 23/10'
ROLLBACK_PHRASE = 'TOTET KHOI PHUC PARTIAL MAP 23/10'
STATEMENT = (
    'Tôi, totet, đã đối chiếu map23/10 với môi trường nơi robot hiện đang đặt và '
    'pose/hướng thực. Tôi chấp thuận sử dụng lại đúng map có SHA hiển thị, thay thế '
    'quyết định PARTIAL do vị trí trước không phù hợp, và cho phép cập nhật riêng '
    'record evidence của map này. Đây không phải ký review NAVIGATION_SUPERVISED, '
    'cấp quyền chuyển động, ARM hoặc gửi Goal.')


def digest(raw): return hashlib.sha256(raw).hexdigest()
def utc(t): return datetime.fromtimestamp(t, timezone.utc).isoformat()
def encoded(value): return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode()


def require(condition, message):
    if not condition: raise ValueError(message)


def regular(path, root):
    path = Path(path)
    require(not path.is_symlink() and path.is_file() and path.resolve().is_relative_to(root.resolve()),
            'File missing/symlink/outside workspace: '+str(path))
    return path


def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def new_file(path, raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    sync_dir(path.parent)


def atomic_restore(path, raw):
    fd,temporary=tempfile.mkstemp(prefix='.map23-rollback-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        os.replace(temporary,path); sync_dir(path.parent)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def api_get(endpoint):
    require(endpoint in ('status','map/meta','navigation/evidence'),'GET route not allowed')
    req=urllib.request.Request('http://127.0.0.1:8765/api/v1/'+endpoint,
                               headers={'Cache-Control':'no-cache'},method='GET')
    with urllib.request.urlopen(req,timeout=5) as response:
        raw=response.read(4*1024*1024+1)
        require(len(raw)<=4*1024*1024,'API response too large')
        return json.loads(raw)


def verify_protected_sources():
    reference=json.loads(regular(OUT/'production_before_sha.json',ROOT).read_text())
    observed={name:digest(regular(ROOT/name,ROOT).read_bytes()) for name in reference
              if name!='config/nav2_evidence_registry.json'}
    require(all(observed[name]==reference[name] for name in observed),
            'Protected source/map changed since preparation; inspect before provisioning')
    return observed


def confirm_terminal(kind):
    require(sys.stdin.isatty() and sys.stdout.isatty(),'Cần Terminal SSH tương tác; không nhận pipe/--yes.')
    require(os.tcgetpgrp(sys.stdin.fileno())==os.getpgrp(),'Cần chạy foreground trong Terminal.')
    phrase=APPLY_PHRASE if kind=='apply' else ROLLBACK_PHRASE
    print('\nMap:',ROOT/MAP_REL,'\nSHA256:',MAP_SHA)
    print(STATEMENT if kind=='apply' else 'Khôi phục đúng bytes registry backup về PARTIAL; giữ evidence mới và mọi lịch sử.')
    print('Chỉ tiếp tục nếu bạn là operator totet và xác nhận nội dung trên.')
    print('Gõ nguyên văn: '+phrase+'\n> ',end='',flush=True)
    answer=sys.stdin.readline(256).strip()
    require(answer==phrase,'Không xác nhận đúng câu; chưa ghi registry.')
    now=time.time()
    return {'kind':kind,'operator':'totet','input_method':'foreground_terminal','phrase':answer,
            'statement':STATEMENT if kind=='apply' else 'Restore previous registry snapshot',
            'confirmed_at_unix':now,'confirmed_at_utc':utc(now),'uid':os.getuid(),
            'os_user':getpass.getuser(),'tty':os.ttyname(sys.stdin.fileno())}


class Provisioner:
    def __init__(self,root,output,catalog,get=api_get,clock=time.time):
        self.root=Path(root).resolve(); self.output=Path(output)
        require(not self.output.is_symlink() and self.output.resolve().is_relative_to(self.root),'Unsafe output directory')
        self.output.mkdir(parents=True,exist_ok=True)
        self.catalog=catalog; self.get=get; self.clock=clock
        self.registry=self.root/'config/nav2_evidence_registry.json'

    @contextmanager
    def lock(self):
        fd=os.open(self.output/'.provisioning.lock',os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0),0o600)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            yield
        finally: os.close(fd)

    def validate_document(self,document):
        require(document.get('version')==1,'Unsupported registry version')
        require(document.get('policy_id')=='NAV2_010_FUNCTIONAL_STOP_20261024','Policy changed; review required')
        require(set(document.get('common',{}))==set(self.catalog.KEYS)-{'map_environment_verified'},'Common schema changed')
        for record in list(document['common'].values())+list(document['maps'].values()):
            self.catalog.verified(record,self.root)
        require(document['maps'][MAP_SHA].get('map_sha256')==MAP_SHA,'Map record binding mismatch')

    def inspect(self):
        raw=regular(self.registry,self.root).read_bytes()
        require(len(raw)<=1024*1024,'Registry too large')
        doc=json.loads(raw); self.validate_document(doc)
        selected=regular(self.root/'config/final_map_path.txt',self.root).read_text().strip()
        target=regular(self.root/MAP_REL,self.root)
        require(Path(selected).resolve()==target.resolve(),'Selected map changed')
        yaml_bytes=target.read_bytes(); meta=yaml.safe_load(yaml_bytes)
        image=Path(meta['image']); image=image if image.is_absolute() else target.parent/image
        image=regular(image,self.root)
        require(digest(yaml_bytes+image.read_bytes())==MAP_SHA,'Map YAML/PGM SHA mismatch')
        require(meta['resolution']==.05,'Map resolution mismatch')
        remote=self.get('navigation/evidence')
        local=self.catalog.manifest(MAP_SHA,self.registry,self.root)
        require(remote==local,'Live manifest differs from current local catalog/map')
        require(all(v['status']=='VALID' for k,v in local['entries'].items() if k!='map_environment_verified'),
                'Another evidence is not VALID; do not change it')
        require(local['entries']['map_environment_verified']['status'] in ('PARTIAL','VALID'),'Map evidence MISSING')
        grid=self.get('map/meta'); status=self.get('status'); now=self.clock()
        require(grid.get('available') is True and grid.get('source')=='live' and
                (grid.get('width'),grid.get('height'))==(464,259) and
                math.isclose(grid.get('resolution',0),.05,abs_tol=1e-8),'Live map metadata mismatch')
        require(bool(grid.get('backend_id')),'Missing API identity')
        require(status.get('navigation_ready') is True and status.get('nav2_active') is True and
                status.get('localization_state')=='LOCALIZED','Nav2/localization not ready')
        require(all(status.get('lifecycle_states',{}).get(k)=='active' for k in NODES),'Lifecycle not active')
        require(status.get('nav_state')=='IDLE' and status.get('active_goal') is None and
                status.get('cancel_pending') is False,'Goal/cancel is active or unknown')
        selected_status=status.get('selected_map',{})
        require(selected_status.get('valid') is True and Path(selected_status.get('yaml','')).resolve()==target.resolve(),
                'Status selected map mismatch')
        require(0<=now-status.get('last_update_ms',0)/1000<=1,'Status stale or clock mismatch')
        pose=status.get('pose',{}); velocity=status.get('velocity',{}); control=status.get('control',{})
        require(pose.get('available') is True and pose.get('frame')=='map' and pose.get('source')=='TF map->base_link'
                and all(isinstance(pose.get(k),(int,float)) and math.isfinite(pose[k]) for k in ('x','y','yaw_deg','timestamp'))
                and 0<=now-pose['timestamp']<=.5,'Map TF stale/invalid')
        require(velocity.get('available') is True and all(isinstance(velocity.get(k),(int,float)) and
                math.isfinite(velocity[k]) and abs(velocity[k])<=1e-6 for k in ('linear','angular')),'Velocity not confirmed ZERO')
        require(control.get('armed') is False and isinstance(control.get('command_epoch'),int),'Robot armed or epoch unknown')
        telemetry=status.get('esp32',{}).get('telemetry',{})
        wheels={k:telemetry.get(k,{}) for k in ('pwm_left','pwm_right','rpm_left','rpm_right')}
        for k,v in wheels.items():
            require(v.get('available') is True and isinstance(v.get('value'),(int,float)) and
                    math.isfinite(v['value']) and abs(v['value'])<=.1 and
                    isinstance(v.get('age_sec'),(int,float)) and 0<=v['age_sec']<=.5,'Wheel telemetry stale/nonzero: '+k)
        require(digest(self.registry.read_bytes())==digest(raw),'Registry changed during inspection')
        return {'captured_at_utc':utc(now),'registry_sha256':digest(raw),'registry':doc,'manifest':local,
                'map':{'yaml':str(target),'image':str(image),'sha256_yaml_and_image':MAP_SHA},
                'identity':{'backend_id':grid['backend_id'],'command_epoch':control['command_epoch']},
                'runtime':{k:status[k] for k in ('navigation_ready','nav2_active','localization_state','nav_state',
                          'active_goal','cancel_pending','lifecycle_states','pose','velocity','last_update_ms')},
                'wheels':wheels,'armed':False,'live_map':grid}

    def check_confirmation(self,confirmation,kind):
        phrase=APPLY_PHRASE if kind=='apply' else ROLLBACK_PHRASE
        require(confirmation.get('kind')==kind and confirmation.get('operator')=='totet' and
                confirmation.get('input_method')=='foreground_terminal' and confirmation.get('phrase')==phrase and
                confirmation.get('uid')==os.getuid(),'Direct operator Terminal confirmation required')
        require(isinstance(confirmation.get('confirmed_at_unix'),(int,float)) and
                0<=self.clock()-confirmation['confirmed_at_unix']<=60,'Confirmation stale/clock changed; run again')

    def new_run(self,prefix):
        return Path(tempfile.mkdtemp(prefix=prefix+'_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_',dir=self.output))

    def prepare_check(self):
        before=self.inspect(); raw=self.registry.read_bytes()
        require(digest(raw)==before['registry_sha256'],'Concurrent registry change')
        run=self.new_run('check')
        new_file(run/'registry.before.json',raw)
        new_file(run/'readonly_snapshot.json',encoded(before))
        return run,before

    def apply(self,before,confirmation):
        self.check_confirmation(confirmation,'apply')
        with self.lock():
            current=self.inspect()
            require(current['registry_sha256']==before['registry_sha256'] and current['identity']==before['identity'],
                    'Registry/API/epoch changed while confirming; no write')
            require(current['manifest']['entries']['map_environment_verified']['status']=='PARTIAL',
                    'Map already VALID or missing; no new provisioning required')
            run=self.new_run('apply'); raw=self.registry.read_bytes()
            require(digest(raw)==before['registry_sha256'],'Concurrent registry change')
            new_file(run/'registry.before.json',raw)
            new_file(run/'before.json',encoded(current))
            old=current['registry']['maps'][MAP_SHA]
            evidence={'record_type':'UNSIGNED_OPERATOR_MAP_REACCEPTANCE','recorded_at_utc':utc(self.clock()),
                      'map':current['map'],'operator_confirmation':confirmation,
                      'source_request':'TOTET: HOÀN TẤT MAP 23/10 EVIDENCE PROVISIONING; current conversation 27/10/2026',
                      'reason':'Operator directly reaccepts map at current location; supersedes exclusion at previous location.',
                      'previous_decision':{'registry_sha256':before['registry_sha256'],'record':old,
                                           'backup_path':str(run/'registry.before.json')},
                      'runtime_readonly':{k:current[k] for k in ('captured_at_utc','identity','runtime','wheels','live_map')},
                      'limitations':'Direct operator statement and read-only localization; no independent pose accuracy measurement, digital signature, receipt, ARM or Goal authorization.',
                      'grants_motion':False,'grants_approval':False}
            evidence_path=run/'operator_map_reacceptance.json'; new_file(evidence_path,encoded(evidence))
            candidate=copy.deepcopy(current['registry'])
            candidate['maps'][MAP_SHA]={**old,'path':str(evidence_path),'sha256':digest(evidence_path.read_bytes()),
                'ready_for_operator_attestation':True,'missing_required_facts':[],
                'classification':'DIRECT_OPERATOR_REACCEPTED_CURRENT_LOCATION',
                'meaning':'Map23/10 đã được totet xác nhận lại trực tiếp trên Terminal cho vị trí hiện tại; operator vẫn tự ký review trên Web. Chưa cấp motion authority.'}
            untouched=copy.deepcopy(candidate); untouched['maps'][MAP_SHA]=old
            require(untouched==current['registry'],'Unexpected non-target catalog change')
            self.validate_document(candidate)
            expected=digest(encoded(candidate))
            transaction={'before_sha256':digest(raw),'after_sha256':expected,'target_map_sha256':MAP_SHA,
                         'evidence_path':str(evidence_path),'confirmation_at_utc':confirmation['confirmed_at_utc']}
            new_file(run/'transaction.json',encoded(transaction))
            final_check=self.inspect()
            require(final_check['registry_sha256']==before['registry_sha256'] and
                    final_check['identity']==before['identity'],'State changed before commit')
            self.check_confirmation(confirmation,'apply')
            require(digest(self.registry.read_bytes())==before['registry_sha256'],'Concurrent registry change before commit')
            try:
                # Existing trusted-local writer: validates every file/hash, fsync + replace + directory fsync.
                self.catalog.write_registry(candidate,self.registry,self.root)
            except BaseException:
                observed=digest(self.registry.read_bytes())
                new_file(run/'result.json',encoded({'status':'WRITE_ERROR_VERIFY_DISK','observed_registry_sha256':observed,
                         'expected_after_sha256':expected,'backup_retained':True}))
                print('Write error; inspect transaction/backup at',run,file=sys.stderr)
                raise
            require(digest(self.registry.read_bytes())==expected,'Unexpected written bytes; inspect '+str(run))
            try:
                local=self.catalog.manifest(MAP_SHA,self.registry,self.root)
                remote=self.get('navigation/evidence')
                require(remote==local and remote['map_sha256']==MAP_SHA and
                        all(r['status']=='VALID' for r in remote['entries'].values()) and
                        len(remote['entries'])==6 and remote['grants_motion'] is False and remote['grants_approval'] is False,
                        'API has not confirmed six matching evidence records')
                new_file(run/'manifest.after.json',encoded(remote))
            except Exception as error:
                new_file(run/'result.json',encoded({'status':'COMMITTED_API_NOT_VERIFIED','error':str(error),
                                                   'registry_after_sha256':expected}))
                raise RuntimeError('Catalog written, API verification failed; no restart/retry/sign. Inspect '+str(run)) from error
            new_file(run/'result.json',encoded({'status':'COMMITTED_VERIFIED_6_OF_6','registry_after_sha256':expected,
                                              'grants_motion':False,'grants_approval':False}))
            return run

    def rollback(self,run,confirmation):
        self.check_confirmation(confirmation,'rollback')
        run=Path(run)
        require(not run.is_symlink() and run.resolve().parent==self.output.resolve() and run.name.startswith('apply_'),
                'Rollback requires an exact apply directory from this tool')
        transaction=json.loads(regular(run/'transaction.json',self.root).read_text())
        raw=regular(run/'registry.before.json',self.root).read_bytes()
        require(digest(raw)==transaction['before_sha256'],'Backup SHA mismatch')
        self.validate_document(json.loads(raw))
        with self.lock():
            self.inspect()
            require(digest(self.registry.read_bytes())==transaction['after_sha256'],'Registry changed since commit; refuse rollback')
            atomic_restore(self.registry,raw)
            require(self.registry.read_bytes()==raw,'Rollback not byte-exact')
            log=run/('rollback_'+str(time.time_ns())+'.json')
            new_file(log,encoded({'status':'ROLLED_BACK_BYTE_EXACT','confirmation':confirmation,
                                 'registry_sha256':digest(raw),'new_evidence_retained':True}))
            return log


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--apply',action='store_true')
    mode.add_argument('--rollback',type=Path,metavar='APPLY_DIRECTORY')
    args=parser.parse_args()
    spec=importlib.util.spec_from_file_location('totet_evidence_catalog',ROOT/'mobile_app/backend/navigation_evidence.py')
    catalog=importlib.util.module_from_spec(spec); spec.loader.exec_module(catalog)
    p=Provisioner(ROOT,OUT,catalog)
    try:
        verify_protected_sources()
        before=p.inspect()
        print('Map SHA đúng. Nav2 READY/LOCALIZED/8 ACTIVE; IDLE, DISARMED, ZERO, fresh TF/PWM/RPM.')
        print('Evidence:',{k:v['status'] for k,v in before['manifest']['entries'].items()})
        if args.apply:
            require(before['manifest']['entries']['map_environment_verified']['status']=='PARTIAL','Map đã VALID; không ghi lại.')
            confirmation=confirm_terminal('apply')
            verify_protected_sources()
            run=p.apply(before,confirmation)
            new_file(run/'protected_after_sha.json',encoded(verify_protected_sources()))
            print('Đã provision và GET xác minh 6/6 VALID. Hồ sơ:',run)
            print('Operator: Web → LẤY CONTEXT NAV2 → tự tích xác nhận → KÝ REVIEW & NHẬN QUYỀN NAV2.')
        elif args.rollback:
            confirmation=confirm_terminal('rollback')
            verify_protected_sources()
            print('Rollback:',p.rollback(args.rollback,confirmation))
        else:
            run,_=p.prepare_check()
            print('READ-ONLY CHECK; registry chưa thay đổi. Snapshot/backup:',run)
            print('Chờ operator tự chạy --apply và xác nhận ở Terminal.')
    except (ValueError,OSError,RuntimeError,KeyError,TypeError) as error:
        print('DỪNG:',error,file=sys.stderr); return 2
    except KeyboardInterrupt:
        print('\nĐã ngắt. Kiểm tra thư mục apply nếu ngắt trong lúc ghi; không tự khởi động lại.',file=sys.stderr)
        return 130
    return 0


if __name__=='__main__': raise SystemExit(main())
