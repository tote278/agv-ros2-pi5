"""Independent localhost AI Training Dashboard, not the robot's Web/API service."""
import argparse
from collections import deque
from datetime import datetime,timezone
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from urllib.parse import urlparse,parse_qs
import zipfile
from .common import ROOT,save_json
from .control import atomic_json

ACTIVE={'STARTING','RUNNING','PAUSED','PAUSING','STOPPING'}


def dataset_summary(path):
    import numpy as np
    with zipfile.ZipFile(path) as z:
        if sum(f.file_size for f in z.infolist())>512*1024*1024:
            raise ValueError('Dataset giải nén quá lớn (>512MiB)')
    with np.load(path,allow_pickle=False) as d:
        x,y,sessions=d['x'],d['y'],d['sessions']
        source=str(d['source'].item()) if 'source' in d else 'REAL_ROSBAG_WEAK_LABEL'
        if x.shape!=(len(y),2,144) or y.shape!=(len(x),12) or len(sessions)!=len(x):
            raise ValueError('Dataset không đúng [N,2,144]/[N,12]/session')
        if not np.isfinite(x).all() or not np.isfinite(y).all() or not np.isin(y,[-1,0,1]).all():
            raise ValueError('Dữ liệu/nhãn không hợp lệ')
        if (x<0).any() or (x>1).any():
            raise ValueError('Feature phải chuẩn hóa [0,1]')
        if not len(x):
            raise ValueError('Dataset không có scan được chấp nhận')
        return {'name':str(path.relative_to(ROOT)),'samples':len(x),
                'sessions':len(set(map(str,sessions))),'source':source,'physical_ground_truth_verified':False,
                'split_ready':len(set(map(str,sessions)))>=3}


class JobManager:
    def __init__(self):
        self.lock=threading.RLock()
        self.processes={}
        self.token=secrets.token_urlsafe(32)
        (ROOT/'jobs').mkdir(exist_ok=True)

    def job(self,jid):
        if not jid or any(c not in '0123456789abcdef_' for c in jid):
            raise ValueError('Job ID không hợp lệ')
        path=ROOT/'jobs'/jid
        if not path.is_dir():
            raise ValueError('Không tìm thấy phiên')
        return path

    def status(self,jid):
        job=self.job(jid)
        status=json.loads((job/'status.json').read_text())
        p=self.processes.get(jid)
        if p is not None and p.poll() is not None and status['status'] in ACTIVE:
            status['status']='FAILED'
            status['metrics']['error']='Worker thoát trước khi ghi kết quả'
            atomic_json(job/'status.json',status)
        elif p is None and status['status'] in ACTIVE and time.time()-status.get('heartbeat_unix_sec',0)>10:
            status['status']='INTERRUPTED'
            atomic_json(job/'status.json',status)
        return {'id':jid,**status}

    def jobs(self):
        result=[]
        for path in sorted((ROOT/'jobs').iterdir(),reverse=True):
            if path.is_dir() and (path/'status.json').exists():
                result.append(self.status(path.name))
        return result

    def datasets(self):
        result=[]
        candidates=set((ROOT/'datasets').glob('*.npz'))|set((ROOT/'runs').glob('*/dataset/*.npz'))
        for path in sorted(candidates):
            try:
                result.append(dataset_summary(path))
            except Exception as e:
                result.append({'name':str(path.relative_to(ROOT)),'error':str(e),'split_ready':False})
        return result

    def models(self):
        result=[]
        for path in sorted((ROOT/'runs').glob('*/manifest.json'),reverse=True):
            try:
                model=json.loads(path.read_text())
                # Detailed metrics/history remain downloadable, avoid huge polling payloads.
                metrics=model.get('metrics',{})
                result.append({'run':path.parent.name,'name':model['name'],'source':model.get('source','SIMULATION'),
                    'purpose':model.get('purpose','LEGACY_RESEARCH'),'author':model.get('author','UNSPECIFIED'),
                    'dataset_sha256':model.get('dataset_sha256'),'metrics':{k:v for k,v in metrics.items()
                        if k in {'test','onnx','parameters','training_sec','source'}},
                    'rl_metrics':{k:{key:value for key,value in metrics.get(k,{}).items() if key!='episodes'}
                                  for k in ['PPO','reactive_baseline']},
                    'artifacts':model['artifacts'],'deployment_approved':False})
            except Exception:
                continue
        return result

    def configure(self,raw):
        if raw.get('operator_confirmed') is not True:
            raise ValueError('Bạn phải xác nhận tự bắt đầu huấn luyện OFFLINE')
        kind=raw.get('kind')
        if kind not in {'DL','RL'}:
            raise ValueError('Chọn DL hoặc RL')
        config={'kind':kind,'purpose':'OPERATOR_TRAINING','author':'OPERATOR',
                'seed':int(raw.get('seed',42)),'epochs':int(raw.get('epochs',15)),
                'steps':int(raw.get('steps',8192)),'batch_size':int(raw.get('batch_size',64)),
                'episodes':int(raw.get('episodes',20)),'n_steps':int(raw.get('n_steps',512)),
                'max_seconds':int(raw.get('max_seconds',3600)),'max_episode_steps':450,
                'dataset':raw.get('dataset','SIM_GENERATE'),'resume':None}
        if not (0<=config['seed']<2**31 and 1<=config['epochs']<=1000 and
                16<=config['steps']<=10_000_000 and 4<=config['batch_size']<=512 and
                1<=config['episodes']<=100 and 16<=config['n_steps']<=4096 and
                10<=config['max_seconds']<=86400):
            raise ValueError('Cấu hình vượt giới hạn cho phép')
        if kind=='DL' and config['dataset']!='SIM_GENERATE':
            path=(ROOT/config['dataset']).resolve()
            path.relative_to(ROOT)
            if path.suffix!='.npz' or not path.is_file() or '.venv' in path.parts:
                raise ValueError('Dataset không hợp lệ')
            summary=dataset_summary(path)
            if not summary['split_ready']:
                raise ValueError('Cần >=3 phiên độc lập; không chia frame cùng phiên để giả validation/test')
            config['dataset']=str(path)
        return config

    def _spawn(self,config,parent=None):
        jid=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')+'_'+secrets.token_hex(4)
        job=ROOT/'jobs'/jid
        job.mkdir(exist_ok=False)
        save_json(job/'config.json',{**config,'resumed_from_job':parent})
        atomic_json(job/'command.json',{'command':'run'})
        atomic_json(job/'status.json',{'status':'STARTING','pid':None,'heartbeat_unix_sec':time.time(),
            'metrics':{},'checkpoint':None,'purpose':config['purpose'],'author':config['author']})
        env=os.environ.copy()
        for key in ['PYTHONPATH','ROS_DOMAIN_ID','RMW_IMPLEMENTATION','CYCLONEDDS_URI']:
            env.pop(key,None)
        env.update({'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
        with (job/'worker.log').open('a') as log:
            process=subprocess.Popen([sys.executable,'-m','ai_research.worker','--job',str(job)],
                                     cwd=ROOT.parent,env=env,stdout=log,stderr=subprocess.STDOUT)
        self.processes[jid]=process
        return self.status(jid)

    def start(self,raw):
        with self.lock:
            if any(job['status'] in ACTIVE for job in self.jobs()) or any(p.poll() is None for p in self.processes.values()):
                raise ValueError('Một phiên đang hoạt động; Pause/Stop trước khi tạo phiên khác')
            return self._spawn(self.configure(raw))

    def action(self,jid,action):
        with self.lock:
            current=self.status(jid)
            job=self.job(jid)
            if action not in {'pause','stop','resume'}:
                raise ValueError('Lệnh không hợp lệ')
            if action=='resume' and current['status'] in {'STOPPED','INTERRUPTED','FAILED'}:
                if any(j['status'] in ACTIVE for j in self.jobs()) or any(p.poll() is None for p in self.processes.values()):
                    raise ValueError('Một phiên khác đang chạy')
                checkpoint=current.get('checkpoint')
                if not checkpoint or not Path(checkpoint).is_file():
                    raise ValueError('Chưa có checkpoint để Resume')
                config=json.loads((job/'config.json').read_text())
                config['resume']=checkpoint
                return self._spawn(config,parent=jid)
            allowed={'pause':{'RUNNING','STARTING'},'stop':ACTIVE,'resume':{'PAUSED','PAUSING'}}
            if current['status'] not in allowed[action]:
                raise ValueError(f"Không thể {action} khi trạng thái {current['status']}")
            atomic_json(job/'command.json',{'command':{'pause':'pause','stop':'stop','resume':'run'}[action]})
            # Requested state only; worker confirms PAUSED/STOPPED after writing checkpoint.
            current['status']={'pause':'PAUSING','stop':'STOPPING','resume':'RUNNING'}[action]
            atomic_json(job/'status.json',{k:v for k,v in current.items() if k!='id'})
            return current

    def close(self):
        for job in self.jobs():
            if job['status'] in ACTIVE:
                atomic_json(self.job(job['id'])/'command.json',{'command':'stop'})


def handler(manager):
    class Handler(BaseHTTPRequestHandler):
        def reply(self,value,status=200):
            body=json.dumps(value,ensure_ascii=False,allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)

        def do_GET(self):
            u=urlparse(self.path)
            try:
                if u.path=='/api/state':
                    return self.reply({'csrf_token':manager.token,'jobs':manager.jobs(),
                        'datasets':manager.datasets(),'models':manager.models(),'robot_connected':False})
                if u.path.startswith('/api/metrics/'):
                    job=manager.job(u.path.rsplit('/',1)[-1])
                    file=job/'metrics.jsonl'
                    if file.exists():
                        with file.open() as f:
                            values=list(deque(f,maxlen=600))
                        return self.reply([json.loads(v) for v in values])
                    return self.reply([])
                if u.path=='/api/checkpoint':
                    jid=parse_qs(u.query).get('job',[''])[0]
                    checkpoint=manager.status(jid).get('checkpoint')
                    if not checkpoint:
                        raise ValueError('Chưa có checkpoint được worker xác nhận')
                    target=Path(checkpoint).resolve()
                    target.relative_to((ROOT/'runs').resolve())
                    if target.suffix not in {'.pt','.zip'} or not target.is_file():
                        raise ValueError('Checkpoint không hợp lệ')
                    body=target.read_bytes()
                    self.send_response(200)
                    self.send_header('Content-Type','application/octet-stream')
                    self.send_header('Content-Disposition',f'attachment; filename="{target.name}"')
                    self.send_header('Content-Length',str(len(body)))
                    self.end_headers();self.wfile.write(body);return
                if u.path=='/api/export':
                    run=parse_qs(u.query).get('run',[''])[0]
                    if not run or Path(run).name!=run:
                        raise ValueError('Model version không hợp lệ')
                    folder=(ROOT/'runs'/run).resolve()
                    folder.relative_to((ROOT/'runs').resolve())
                    manifest=json.loads((folder/'manifest.json').read_text())
                    from .common import sha256
                    bundle=io.BytesIO()
                    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as archive:
                        archive.write(folder/'manifest.json',f'{run}/manifest.json')
                        for name,digest in manifest['artifacts'].items():
                            target=(folder/name).resolve()
                            target.relative_to(folder)
                            if sha256(target)!=digest:
                                raise ValueError(f'Artifact hash mismatch: {name}')
                            archive.write(target,f'{run}/{name}')
                    body=bundle.getvalue()
                    self.send_response(200)
                    self.send_header('Content-Type','application/zip')
                    self.send_header('Content-Disposition',f'attachment; filename="{run}.zip"')
                    self.send_header('Content-Length',str(len(body)))
                    self.end_headers();self.wfile.write(body);return
                if u.path=='/api/artifact':
                    query=parse_qs(u.query)
                    run=query.get('run',[''])[0];name=query.get('file',[''])[0]
                    folder=(ROOT/'runs'/run).resolve()
                    folder.relative_to(ROOT/'runs')
                    manifest=json.loads((folder/'manifest.json').read_text())
                    if name not in manifest['artifacts'] or Path(name).name!=name:
                        raise ValueError('Artifact không được đăng ký')
                    target=folder/name
                    from .common import sha256
                    if sha256(target)!=manifest['artifacts'][name]:
                        raise ValueError('Artifact checksum không khớp manifest')
                    body=target.read_bytes()
                    self.send_response(200)
                    self.send_header('Content-Type','application/octet-stream')
                    self.send_header('Content-Disposition',f'attachment; filename="{name}"')
                    self.send_header('Content-Length',str(len(body)))
                    self.end_headers();self.wfile.write(body);return
                name={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}.get(u.path)
                if not name:
                    return self.reply({'error':'Not found'},404)
                body=(ROOT/'dashboard_ui'/name).read_bytes()
                self.send_response(200)
                self.send_header('Content-Type',{'index.html':'text/html; charset=utf-8',
                                                'app.js':'application/javascript','style.css':'text/css'}[name])
                self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'")
                self.send_header('Content-Length',str(len(body)))
                self.end_headers();self.wfile.write(body)
            except Exception as e:
                self.reply({'error':str(e)},400)

        def do_POST(self):
            self.connection.settimeout(15)
            u=urlparse(self.path)
            if not secrets.compare_digest(self.headers.get('X-Training-Token',''),manager.token):
                return self.reply({'error':'Phiên Dashboard không hợp lệ; refresh rồi xác nhận lại'},403)
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=64*1024*1024:
                    raise ValueError('Request phải trong 1..64MiB')
                raw=self.rfile.read(length)
                if u.path=='/api/datasets/upload':
                    query=parse_qs(u.query)
                    name=query.get('name',[''])[0]
                    if Path(name).name!=name or not name.endswith('.npz') or not name:
                        raise ValueError('Chỉ nhận tên file NPZ, không đường dẫn')
                    folder=ROOT/'datasets'
                    folder.mkdir(exist_ok=True)
                    target=folder/name
                    if target.exists():
                        raise ValueError('Không ghi đè dataset cũ; hãy dùng tên mới')
                    # Validate temporary user upload before committing, never load pickle.
                    temp=folder/(secrets.token_hex(8)+'.upload')
                    try:
                        with temp.open('xb') as f:
                            f.write(raw)
                        dataset_summary(temp)
                        with target.open('xb') as f:
                            f.write(raw)
                    finally:
                        if temp.exists():
                            temp.unlink()  # Only this request's temporary upload, not user datasets.
                    return self.reply(dataset_summary(target))
                if length>64*1024:
                    raise ValueError('Cấu hình JSON quá lớn')
                body=json.loads(raw)
                if u.path=='/api/jobs':
                    return self.reply(manager.start(body),201)
                parts=u.path.strip('/').split('/')
                if len(parts)==4 and parts[:2]==['api','jobs']:
                    return self.reply(manager.action(parts[2],parts[3]))
                self.reply({'error':'Not found'},404)
            except Exception as e:
                self.reply({'error':str(e)},400)
    return Handler


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8785)
    a=p.parse_args()
    manager=JobManager()
    server=ThreadingHTTPServer(('127.0.0.1',a.port),handler(manager))
    print(f'TOTET AI Training Dashboard: http://127.0.0.1:{a.port} — OFFLINE, không kết nối robot',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        manager.close()
        server.server_close()


if __name__=='__main__':
    main()
