"""Process isolation: a blocked inference backend cannot block a ROS callback forever."""
import multiprocessing as mp
import hashlib
import threading

class IsolatedInference:
    def __init__(self,worker,args=(),startup=10.):
        ctx=mp.get_context('spawn');self.pipe,child=ctx.Pipe();self.lock=threading.Lock();self.failed=False
        self.process=ctx.Process(target=worker,args=(child,*args),daemon=True);self.process.start();child.close()
        if not self.pipe.poll(startup):self.close();raise TimeoutError('INFERENCE_START_TIMEOUT')
        if self.pipe.recv()!='READY':self.close();raise RuntimeError('INFERENCE_LOAD_REJECTED')
    def predict(self,observation,timeout=.1):
        with self.lock:
            if self.failed or not self.process.is_alive():raise RuntimeError('INFERENCE_DISABLED_REQUIRES_OPERATOR_RESTART')
            try:
                self.pipe.send(observation)
                if not self.pipe.poll(timeout):self.close();raise TimeoutError('INFERENCE_WATCHDOG')
                result=self.pipe.recv()
                if isinstance(result,dict):self.close();raise RuntimeError('INFERENCE_BACKEND_ERROR')
                return result
            except (EOFError,BrokenPipeError):self.close();raise RuntimeError('INFERENCE_PROCESS_LOST')
    def close(self):
        self.failed=True
        if self.process.is_alive():self.process.terminate();self.process.join(.5)
        if self.process.is_alive():self.process.kill();self.process.join(.5)
        self.pipe.close()

def ppo_worker(conn,path,expected_sha):
    try:
        import os
        os.environ['OMP_NUM_THREADS']='1'
        if hashlib.sha256(open(path,'rb').read()).hexdigest()!=expected_sha:raise ValueError('MODEL_SHA_MISMATCH')
        from stable_baselines3 import PPO
        import torch
        torch.set_num_threads(1);model=PPO.load(path,device='cpu')
        if model.observation_space.shape!=(85,) or model.action_space.shape!=(2,):raise ValueError('MODEL_CONTRACT_MISMATCH')
        conn.send('READY')
        while True:
            observation=conn.recv();action,_=model.predict(observation,deterministic=True);conn.send(action.tolist())
    except Exception:
        try:conn.send({'error':'MODEL_LOAD_OR_INFERENCE_FAILED'})
        except (OSError,EOFError):pass
    finally:conn.close()
