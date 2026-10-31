#!/usr/bin/env python3
"""Inventory/check Markdown; reading is acknowledged explicitly by the agent.

This is a session-start helper, NOT a scheduler and NOT an automatic reader.
No ROS/serial/runtime operations. Symlink directories are inventoried separately
and not followed, preventing external traversal and cycles.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / 'docs/AGV_CONTEXT_READ_RECEIPTS.json'
VN = timezone(timedelta(hours=7))


def classify(path):
    parts = Path(path).parts
    if any(p in ('.venv','venv','node_modules','site-packages','.git') for p in parts):
        return 'THIRD_PARTY', 'Dependency/license/VCS metadata; no robot truth'
    if any(p in ('build','install','.pytest_cache','__pycache__','.cache') for p in parts):
        return 'GENERATED', 'Build/install/cache artifact; source docs remain required'
    if 'backups' in parts or 'backup' in parts:
        return 'BACKUP', None
    if parts[0]=='logs':
        return 'TEST_REPORT', None
    if path.startswith(('AGV_PROGRESS_2026-09','AGV_PROGRESS_2026-10-0','AGV_MAPPING_FIX_','AGV_SLAM_TUNING_')):
        return 'HISTORICAL', None
    return 'PROJECT', None


def inventory(root=ROOT):
    records=[];symlinks=[]
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in sorted(dirs):
            p=Path(directory)/name
            if p.is_symlink():
                symlinks.append({'path':str(p.relative_to(root)), 'target':os.readlink(p),
                                 'reason':'Directory alias not recursively followed; canonical source inventoried'})
        for name in sorted(files):
            if not name.endswith('.md'):continue
            p=Path(directory)/name;rel=str(p.relative_to(root));category,reason=classify(rel)
            try:
                raw=p.read_bytes();stat=p.stat()
                record={'path':rel,'category':category,'sha256':hashlib.sha256(raw).hexdigest(),
                        'mtime_ns':stat.st_mtime_ns,'bytes':len(raw),'lines':len(raw.splitlines()),
                        'excluded_reason':reason}
            except OSError as error:
                record={'path':rel,'category':category,'error':str(error),'excluded_reason':None}
            records.append(record)
    return sorted(records,key=lambda r:r['path']),symlinks


def ledger():
    if not LEDGER.exists():return {'reads':{}}
    return json.loads(LEDGER.read_text())


def check(records, receipts, now=None):
    moment = now or datetime.now(VN)
    if moment.tzinfo is None:
        raise ValueError('Audit time must be timezone-aware')
    day=moment.astimezone(VN).date().isoformat();required=[];excluded=[];read=[]
    for r in records:
        if r['excluded_reason']:
            excluded.append(r);continue
        previous=receipts.get('reads',{}).get(r['path'],{})
        if (not r.get('error') and previous.get('day_vn')==day
                and previous.get('sha256')==r.get('sha256')):
            read.append(r)
        else:
            required.append({**r,'read_reason':'NEW_DAY' if previous.get('day_vn')!=day else 'CHANGED_OR_UNREAD'})
    return {'date_vn':day,'total':len(records),'fully_read':len(read),'required':required,
            'excluded':excluded,'ready':not required}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('inventory','check','ack'))
    parser.add_argument('paths',nargs='*')
    parser.add_argument('--sha256',help='Required for ack: the hash observed with the complete read')
    parser.add_argument('--complete',action='store_true',help='Agent confirms it actually read to EOF')
    args=parser.parse_args();records,symlinks=inventory()
    if args.command=='inventory':
        print(json.dumps({'time_vn':datetime.now(VN).isoformat(),'files':records,'symlink_directories':symlinks},ensure_ascii=False,indent=2));return
    value=ledger()
    if args.command=='ack':
        if not args.complete or not args.sha256 or len(args.paths)!=1:
            parser.error('ack needs one path, --complete and the SHA256 observed during actual full read')
        record=next((r for r in records if r['path']==args.paths[0]),None)
        if not record or record.get('sha256')!=args.sha256:
            parser.error('File missing or changed since read; read current file again')
        now=datetime.now(VN)
        value['reads'][record['path']]={'sha256':args.sha256,'day_vn':now.date().isoformat(),
            'read_at_vn':now.isoformat(),'mtime_ns':record['mtime_ns'],'evidence':'Explicit agent EOF acknowledgement'}
        # Atomic metadata output, never modifies a project document or robot file.
        tmp=LEDGER.with_suffix('.json.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n');tmp.replace(LEDGER)
        print(json.dumps({'acknowledged':record['path']}));return
    result=check(records,value);result['symlink_directories']=symlinks
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['ready'] else 2)


if __name__=='__main__':main()
