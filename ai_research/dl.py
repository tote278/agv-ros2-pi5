"""Small 1D CNN with explicit weak-label provenance, session split and CPU export."""
import argparse
import json
import time
from pathlib import Path
import numpy as np
import torch
from torch import nn
from .common import BINS, SECTORS, MAX_RANGE, new_run, save_json, registry, sha256
from .data import preprocess, session_split


class RiskCNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.network = nn.Sequential(
            nn.Conv1d(2,16,5,padding=2,padding_mode='circular'),nn.ReLU(),
            nn.Conv1d(16,16,3,padding=1,padding_mode='circular'),nn.ReLU(),
            nn.Conv1d(16,1,1),nn.AdaptiveMaxPool1d(SECTORS))

    def forward(self,x):
        return self.network(x).squeeze(1)


def simulated_dataset(output,sessions=15,per_session=160,seed=42):
    from .env import TotetEnv
    if sessions<3 or per_session<1:
        raise ValueError('Need >=3 sessions and positive samples')
    xs,ys,ids = [],[],[]
    for s in range(sessions):
        rng = np.random.default_rng(seed+s)
        env = TotetEnv()
        env.reset(seed=seed+s)
        for _ in range(per_session):
            env.obstacles = [(rng.uniform(-.9,.9),rng.uniform(-.8,.8),rng.uniform(.05,.18),False)
                             for _ in range(int(rng.integers(2,8)))]
            for trial in range(100):
                env.pose = np.array([rng.uniform(-1,1),rng.uniform(-.8,.8),rng.uniform(-np.pi,np.pi)])
                if not env.collision():
                    break
            else:
                raise RuntimeError('Could not create a collision-free simulation sample')
            angles = np.linspace(-np.pi,np.pi,720,endpoint=False)
            ranges = env.rays(angles)
            # Explicit synthetic noise/dropout, never called a recorded TOTET sensor.
            ranges = np.maximum(.01,ranges+rng.normal(0,.004,len(ranges)))
            if rng.random()<.25:
                start = int(rng.integers(0,len(ranges)))
                ranges[np.arange(start,start+int(rng.integers(5,100)))%len(ranges)] = np.nan
            x,y,_ = preprocess(ranges,-np.pi,2*np.pi/len(ranges),.01,MAX_RANGE)
            xs.append(x);ys.append(y);ids.append(f'SIM_seed_{seed+s}')
    output = Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    np.savez_compressed(output,x=np.array(xs),y=np.array(ys),sessions=np.array(ids),
                        source=np.array('SIMULATION'),seed=np.array(seed))
    save_json(output.with_suffix('.json'),{'source':'SIMULATION', 'seed':seed,'sessions':sessions,
        'samples':len(xs),'labels':'SIMULATED_GEOMETRIC_PROXIMITY_NOT_REAL_COLLISION_GROUND_TRUTH',
        'sha256':sha256(output),'robot_geometry':'TOTET dimensional reference; simulated scene/sensor'})


def metrics(y,p,threshold):
    valid = y>=0
    yt = y[valid].astype(bool)
    yp = p[valid]>=threshold
    tp,tn,fp,fn = [int(z.sum()) for z in [yt&yp,~yt&~yp,~yt&yp,yt&~yp]]
    precision = tp/(tp+fp) if tp+fp else 0.
    recall = tp/(tp+fn) if tp+fn else None
    brier = float(np.mean((p[valid]-y[valid])**2)) if valid.any() else None
    return {'known_sector_labels':int(valid.sum()),'unknown_sector_labels':int((~valid).sum()),
            'confusion_matrix_tn_fp_fn_tp':[[tn,fp],[fn,tp]],'precision':precision,'recall':recall,
            'false_negative_count':fn,'false_negative_rate':fn/(tp+fn) if tp+fn else None,
            'brier_score':brier,'threshold':float(threshold)}


def prediction(model,x):
    with torch.inference_mode():
        return torch.sigmoid(model(torch.from_numpy(x))).cpu().numpy()


def select_threshold(y,p):
    candidates = []
    for t in np.linspace(.1,.9,17):
        m = metrics(y,p,t)
        precision,recall = m['precision'],m['recall'] or 0.
        f2 = 5*precision*recall/(4*precision+recall) if 4*precision+recall else 0.
        candidates.append((f2,t))
    return float(max(candidates)[1])


def export_and_benchmark(model,run):
    import onnx
    import onnxruntime as ort
    model.eval()
    example = torch.zeros(1,2,BINS)
    torch.onnx.export(model,example,str(run/'model.onnx'),input_names=['scan'],output_names=['risk_logits'],
                      dynamic_axes={'scan':{0:'batch'},'risk_logits':{0:'batch'}},opset_version=17,dynamo=False)
    onnx.checker.check_model(str(run/'model.onnx'))
    opts = ort.SessionOptions()
    opts.intra_op_num_threads=1
    opts.inter_op_num_threads=1
    session = ort.InferenceSession(str(run/'model.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
    rng = np.random.default_rng(2)
    test = rng.random((10,2,BINS),dtype=np.float32)
    with torch.inference_mode():
        native = model(torch.from_numpy(test)).numpy()
    exported = session.run(None,{'scan':test})[0]
    error = float(np.max(np.abs(native-exported)))
    if error>1e-4:
        raise RuntimeError(f'ONNX parity error {error}')
    for _ in range(25):
        session.run(None,{'scan':test[:1]})
    times=[]
    for _ in range(300):
        t=time.perf_counter_ns()
        session.run(None,{'scan':test[:1]})
        times.append((time.perf_counter_ns()-t)/1e6)
    import platform
    return {'host':platform.machine(),'provider':'CPUExecutionProvider','threads':1,'batch':1,
            'onnx_parity_max_abs':error,'latency_ms_p50':float(np.percentile(times,50)),
            'latency_ms_p95':float(np.percentile(times,95)),'latency_ms_max':float(max(times)),
            'scope':'MODEL_ONLY_not_full_ROS_pipeline','iterations':300}


def train(dataset,epochs=15,seed=42,resume=None,control=None,batch_size=64):
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    dataset=Path(dataset)
    with np.load(dataset,allow_pickle=False) as d:
        x,y,sessions = d['x'].copy(),d['y'].copy(),d['sessions'].copy()
        source=str(d['source'].item()) if 'source' in d else 'REAL_ROSBAG_WEAK_LABEL'
    if x.shape!=(len(y),2,BINS) or y.shape!=(len(x),SECTORS) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('Invalid dataset dimensions/nonfinite values')
    if not np.isin(y,[-1,0,1]).all() or len(sessions)!=len(x):
        raise ValueError('Invalid labels/session count')
    splits = session_split(sessions,seed)
    masks={k:np.array([splits[str(s)]==k for s in sessions]) for k in ['train','validation','test']}
    if any(not mask.any() for mask in masks.values()):
        raise ValueError('Empty session split')
    if any(not (y[mask]>=0).any() for mask in masks.values()):
        raise ValueError('Split contains no known labels')
    positives = int((y[masks['train']]==1).sum())
    negatives = int((y[masks['train']]==0).sum())
    if positives==0 or negatives==0:
        raise ValueError('Need positive and negative training labels')
    run=new_run('TOTET-DL-V1')
    if control:
        control.active_run=run
    model=RiskCNN()
    opt=torch.optim.Adam(model.parameters(),lr=.003)
    start=0
    if resume:
        state=torch.load(resume,map_location='cpu',weights_only=False)
        if state['dataset_sha256']!=sha256(dataset) or state['seed']!=seed:
            raise ValueError('Resume dataset/seed differs; use an explicitly new experiment')
        model.load_state_dict(state['model']);opt.load_state_dict(state['optimizer'])
        start=state['epoch']
    end_epoch=epochs if control else start+epochs
    if end_epoch<=start:
        raise ValueError('Checkpoint đã đạt mục tiêu epochs; không tự train thêm')
    loss_fn=nn.BCEWithLogitsLoss(reduction='none',pos_weight=torch.tensor(negatives/positives))
    train_ids=np.flatnonzero(masks['train'])
    history=[]
    began=time.perf_counter()
    best_loss=float('inf')
    best_state=None
    for epoch in range(start,end_epoch):
        model.train()
        ids=np.random.default_rng(seed+epoch).permutation(train_ids)
        loss_total=0.
        for b in range(0,len(ids),batch_size):
            ii=ids[b:b+batch_size]
            target=torch.from_numpy(y[ii])
            valid=target>=0
            if not valid.any():
                continue
            logits=model(torch.from_numpy(x[ii]))
            loss=loss_fn(logits,target.clamp(min=0))[valid].mean()
            opt.zero_grad();loss.backward();opt.step()
            loss_total+=float(loss.detach())*len(ii)
            if control:
                def checkpoint():
                    path=run/'resume_checkpoint.pt'
                    temporary=run/'resume_checkpoint.pt.tmp'
                    torch.save({'model':model.state_dict(),'optimizer':opt.state_dict(),'epoch':epoch,
                                'dataset_sha256':sha256(dataset),'seed':seed,'source':source,
                                'resume_semantics':'Restart current epoch; not exact batch-position resume'},temporary)
                    temporary.replace(path)
                    return path
                acc=float(((logits.detach()>=0)==(target>=.5))[valid].float().mean())
                progress=(epoch+(b+len(ii))/len(ids))/end_epoch
                control.poll(checkpoint,{'epoch':epoch+1,'epochs':end_epoch,'loss':float(loss.detach()),
                                         'accuracy':acc,'progress':progress,'kind':'DL'})
        model.eval()
        vp=prediction(model,x[masks['validation']])
        vy=y[masks['validation']]
        known=vy>=0
        val_loss=float(np.mean((vp[known]-vy[known])**2))
        history.append({'epoch':epoch+1,'train_loss':loss_total/len(ids),'validation_brier':val_loss})
        if val_loss<best_loss:
            best_loss=val_loss
            best_state={k:v.detach().clone() for k,v in model.state_dict().items()}
        if (epoch+1)%5==0 or epoch+1==end_epoch:
            state={'model':model.state_dict(),'optimizer':opt.state_dict(),'epoch':epoch+1,
                   'dataset_sha256':sha256(dataset),'seed':seed,'source':source}
            torch.save(state,run/f'checkpoint_epoch_{epoch+1}.pt')
    model.load_state_dict(best_state)
    model.eval()
    threshold=select_threshold(y[masks['validation']],prediction(model,x[masks['validation']]))
    result={k:metrics(y[mask],prediction(model,x[mask]),threshold) for k,mask in masks.items()}
    result.update({'source':source,'labels':'GEOMETRIC_PROXIMITY_WEAK_LABEL_NOT_REAL_COLLISION_GROUND_TRUTH',
                   'physical_ground_truth':False,'training_sec':time.perf_counter()-began,
                   'parameters':sum(p.numel() for p in model.parameters()),'history':history,
                   'session_split':splits,'split_samples':{k:int(v.sum()) for k,v in masks.items()},
                   'confidence':'Entropy-derived certainty; NOT safety probability/calibrated confidence',
                   'purpose':control.config['purpose'] if control else 'MANUAL_OPERATOR_CLI',
                   'author':control.config['author'] if control else 'OPERATOR'})
    torch.save({'model':model.state_dict(),'threshold':threshold,'seed':seed,'source':source,
                'dataset_sha256':sha256(dataset),'architecture':'RiskCNN_v1'},run/'model.pt')
    save_json(run/'metrics.json',result)
    try:
        benchmark=export_and_benchmark(model,run)
        result['onnx']=benchmark
        result['onnx_status']='PASS'
    except Exception as e:
        result['onnx_status']='FAIL'
        result['onnx_error']=f'{type(e).__name__}: {e}'
    save_json(run/'metrics.json',result)
    files=[run/'model.pt',run/'metrics.json']
    if result['onnx_status']=='PASS':
        files.append(run/'model.onnx')
    files+=sorted(run.glob('checkpoint_epoch_*.pt'))
    registry(run,'TOTET-DL-V1',files,{'seed':seed,'dataset_sha256':sha256(dataset),
        'source':source,'threshold':threshold,'resume_from':str(resume) if resume else None,
        'metrics':result,'purpose':result['purpose'],'author':result['author'],
        'config':{'epochs_requested':epochs,'start_epoch':start,'batch_size':batch_size,'learning_rate':.003,
                  'bins':BINS,'sectors':SECTORS,'normalization_max_m':MAX_RANGE,'weak_risk_distance_m':.35,
                  'threshold_selection':'Validation sector F2; test not used to tune'},
        'angles':'body frame sectors ascending [-pi,pi),144 bins,12 sectors'})
    print(json.dumps({'run':str(run),'test':result['test'],'onnx':result['onnx_status']}))
    return run


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--dataset',type=Path,required=True)
    p.add_argument('--generate-sim',action='store_true')
    p.add_argument('--epochs',type=int,default=15)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--resume',type=Path)
    a=p.parse_args()
    if a.epochs<1:
        p.error('epochs must be positive')
    if a.generate_sim:
        simulated_dataset(a.dataset,seed=a.seed)
    train(a.dataset,a.epochs,a.seed,a.resume)
