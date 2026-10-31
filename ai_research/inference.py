"""Observation only: validity/age checks, model checksum, no control interfaces."""
import argparse
import json
import math
from pathlib import Path
import time
import numpy as np
from .common import SECTORS, sha256, save_json
from .data import preprocess


class RiskInference:
    def __init__(self,run):
        import onnxruntime as ort
        self.run=Path(run)
        self.manifest=json.loads((self.run/'manifest.json').read_text())
        if self.manifest['name']!='TOTET-DL-V1' or not self.manifest['research_only']:
            raise ValueError('Not a research DL artifact')
        for name in ['model.onnx','metrics.json']:
            if sha256(self.run/name)!=self.manifest['artifacts'].get(name):
                raise ValueError(f'Artifact checksum mismatch: {name}')
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=opts.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(self.run/'model.onnx'),sess_options=opts,
                                         providers=['CPUExecutionProvider'])
        self.threshold=float(self.manifest['threshold'])

    @staticmethod
    def unknown(reason):
        return {'state':'UNKNOWN','reason':reason,'risk_score':None,'confidence':None,
                'sectors':[],'research_only':True,'motion_permission':False}

    def features(self,x,age_sec=0.,frame_verified=True):
        if not frame_verified:
            return self.unknown('UNVERIFIED_SENSOR_EXTRINSIC')
        if not math.isfinite(age_sec) or age_sec<0 or age_sec>.5:
            return self.unknown('STALE_OR_INVALID_TIMESTAMP')
        if x.shape!=(2,144) or not np.isfinite(x).all() or (x<0).any() or (x>1).any():
            return self.unknown('INVALID_FEATURES')
        coverage=x[1].reshape(SECTORS,-1).mean(1)
        if coverage.mean()<.8:
            return self.unknown('INSUFFICIENT_VALID_SCAN_COVERAGE')
        logits=self.session.run(None,{'scan':x[None].astype(np.float32)})[0][0]
        if not np.isfinite(logits).all():
            return self.unknown('NONFINITE_MODEL_OUTPUT')
        probs=1/(1+np.exp(-np.clip(logits,-40,40)))
        known=coverage>=.8
        p=probs[known]
        entropy=-(p*np.log(np.maximum(p,1e-8))+(1-p)*np.log(np.maximum(1-p,1e-8)))/math.log(2)
        certainty=float(np.mean(1-entropy))
        sectors=[{'start_deg':-180+i*30,'end_deg':-150+i*30,'state':
                  ('RISK' if probs[i]>=self.threshold else 'LOW_RISK') if known[i] else 'UNKNOWN',
                  'risk_score':float(probs[i]) if known[i] else None,'coverage':float(coverage[i])}
                 for i in range(SECTORS)]
        return {'state':'RISK' if (probs[known]>=self.threshold).any() else
                 ('UNKNOWN' if not known.all() else 'LOW_RISK'),
                'risk_score':float(probs[known].max()) if known.any() else None,
                'confidence':certainty,'confidence_kind':'UNCALIBRATED_ENTROPY_CERTAINTY_NOT_SAFETY_PROBABILITY',
                'sectors':sectors,'threshold':self.threshold,'age_sec':age_sec,
                'training_source':self.manifest['source'],'research_only':True,'motion_permission':False}

    def scan(self,ranges,angle_min,angle_increment,range_min,range_max,yaw,age_sec):
        if yaw is None:
            return self.unknown('UNVERIFIED_SENSOR_EXTRINSIC')
        try:
            x,_,_=preprocess(ranges,angle_min,angle_increment,range_min,range_max,yaw)
        except (ValueError,TypeError):
            return self.unknown('INVALID_LASERSCAN')
        return self.features(x,age_sec)


def replay(run,dataset,output):
    from .dl import metrics
    engine=RiskInference(run)
    with np.load(dataset,allow_pickle=False) as d:
        x,y,ids=d['x'],d['y'],d['sessions']
        results=[engine.features(frame) for frame in x]
    scores=np.array([[s['risk_score'] if s['risk_score'] is not None else np.nan
                       for s in r['sectors']] if r['sectors'] else [np.nan]*SECTORS for r in results])
    yy=np.where(np.isfinite(scores),y,-1)
    agreement=metrics(yy,np.nan_to_num(scores),engine.threshold)
    report={'source':'OFFLINE_FILE_REPLAY','samples':len(x),'sessions':sorted(set(map(str,ids))),
            'states':{s:sum(r['state']==s for r in results) for s in ['RISK','LOW_RISK','UNKNOWN']},
            'weak_label_agreement_only':agreement,'real_collision_ground_truth':False,
            'ros_node_started':False,'control_commands_sent':0,'results':results}
    save_json(output,report)
    print(json.dumps({k:v for k,v in report.items() if k!='results'}))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--model-run',type=Path,required=True)
    p.add_argument('--dataset',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():
        p.error('Do not overwrite replay evidence')
    replay(a.model_run,a.dataset,a.output)
