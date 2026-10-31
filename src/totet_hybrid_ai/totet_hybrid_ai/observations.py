"""SI context normalization and latest-only inference outside ROS callbacks."""
import threading
import time
import numpy as np
from .models import IsolatedInference, model_state
from .sensors import finite

AUX_NAMES=('odom','plan','sonar_left','sonar_center','sonar_right','imu')


def rl_observation(features,samples,health,sync_window=.2):
    if not all(health.get(n,{}).get('valid') for n in AUX_NAMES):
        raise ValueError('RL_REQUIRED_INPUT_UNAVAILABLE')
    ages=[health[n].get('header_age_sec') for n in AUX_NAMES]
    if 'scan' in health:ages.append(health['scan'].get('header_age_sec'))
    if not all(finite(a) for a in ages) or max(ages)-min(ages)>sync_window:
        raise ValueError('RL_INPUTS_UNSYNCHRONIZED')
    odom,goal,imu=samples['odom'],samples['plan'],samples['imu']
    aux=[odom['vx']/.10,odom['wz']/.30,goal['x']/4.,goal['y']/4.,
         *[samples['sonar_'+k]['distance_m']/4. for k in ('left','center','right')],imu['gyro_z']/.30]
    x=np.concatenate((np.asarray(features,dtype=np.float32).reshape(-1),np.array(aux,np.float32)))[None,:]
    if x.shape!=(1,296) or not np.isfinite(x).all() or (np.abs(x[:,288:])>1).any():
        raise ValueError('RL_INPUT_OUTSIDE_REVIEWED_NORMALIZATION')
    return x


def gate_model_inputs(results,requirements,health,sync_window=.2):
    """Recheck all evidence every tick, even if no new scan was submitted."""
    output={k:dict(v) for k,v in results.items()}
    for kind,names in requirements.items():
        missing=[n for n in names if not health.get(n,{}).get('valid')]
        ages=[health.get(n,{}).get('header_age_sec') for n in names]
        synced=bool(ages) and all(finite(a) for a in ages) and max(ages)-min(ages)<=sync_window
        if missing or not synced:
            output[kind]={'valid':False,'state':'DEGRADED','output':None,
                          'reason':'MODEL_INPUT_NOT_FRESH: '+','.join(missing) if missing else 'MODEL_INPUT_UNSYNCHRONIZED'}
    return output


class ModelRunner:
    """One queued latest observation per model; one in-flight job per process."""
    def __init__(self,specs,deadline=.08):
        self.specs=specs;self.engines={k:IsolatedInference(v,deadline_sec=deadline) for k,v in specs.items()}
        self.lock=threading.Lock();self.pending={};self.inflight={};self.output={}
        self.replaced=0;self.failures=0;self.stop=threading.Event()
        self.thread=threading.Thread(target=self._run,name='ai-inference',daemon=True);self.thread.start()

    def offer(self,kind,array,input_mono,input_stamp):
        if kind not in self.engines:return False
        with self.lock:
            if kind in self.pending:self.replaced+=1
            self.pending[kind]=(array.copy(),input_mono,input_stamp)
        return True

    def results(self):
        with self.lock:return {k:dict(v) for k,v in self.output.items()}

    def metrics(self):
        with self.lock:
            return {'queue_capacity_per_model':1,'queue_depth':len(self.pending),'replaced_jobs':self.replaced,
                    'failures':self.failures,'latencies_ms':{k:list(e.latencies) for k,e in self.engines.items()}}

    def _run(self):
        try:
            while not self.stop.wait(.005):
                for kind,engine in self.engines.items():
                    if engine.state=='UNLOADED' or (engine.state=='ERROR' and time.monotonic()-engine.failed_at>=.5):
                        engine.start()
                    reply=engine.poll()
                    if reply is not None:
                        meta=self.inflight.pop(kind,(None,None))
                        reply.update(input_received_mono=meta[0],input_stamp_sec=meta[1],state='VALID' if reply.get('valid') else engine.state)
                        with self.lock:
                            self.output[kind]=reply
                            if not reply.get('valid'):self.failures+=1
                    if engine.state=='MODEL_BLOCKED':
                        with self.lock:self.output[kind]={**model_state(None),'reason':engine.reason}
                    if engine.state=='IDLE':
                        with self.lock:job=self.pending.pop(kind,None)
                        if job and 0<=time.monotonic()-job[1]<=.5:
                            try:
                                engine.submit(job[0]);self.inflight[kind]=job[1:]
                            except (ValueError,OSError,EOFError) as error:
                                with self.lock:self.output[kind]={'valid':False,'state':'ERROR','reason':str(error)[:300]}
        except Exception as error:
            with self.lock:
                self.failures+=1
                for kind in self.engines:self.output[kind]={'valid':False,'state':'ERROR','reason':'RUNNER_FAILURE: '+str(error)[:300]}
        finally:
            for engine in self.engines.values():engine.close()

    def close(self):
        self.stop.set();self.thread.join(timeout=2)
        if self.thread.is_alive():raise RuntimeError('MODEL_RUNNER_SHUTDOWN_TIMEOUT')
