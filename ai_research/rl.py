"""PPO train/resume and paired-seed benchmark; never connected to ROS."""
import argparse
import json
import time
from pathlib import Path
import numpy as np
import torch
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback,BaseCallback,CallbackList
from .common import new_run, registry, save_json, sha256
from .env import TotetEnv, reactive_baseline


def benchmark(model, episodes=20, seed=10000, max_steps=450):
    results = {}
    for name in ['PPO','reactive_baseline']:
        records = []
        for i in range(episodes):
            env = TotetEnv(max_steps=max_steps)
            obs,_ = env.reset(seed=seed+i)
            total = 0.
            started = time.perf_counter()
            while True:
                a = model.predict(obs,deterministic=True)[0] if name=='PPO' else reactive_baseline(env)
                obs,reward,terminated,truncated,info = env.step(a)
                total += reward
                if terminated or truncated:
                    break
            records.append({**info,'seed':seed+i,'reward':total,'timeout':bool(truncated),
                            'compute_sec':time.perf_counter()-started})
        results[name] = {'episodes':records,'success_rate':float(np.mean([r['success'] for r in records])),
                        'collision_rate':float(np.mean([r['collision'] for r in records])),
                        'timeout_rate':float(np.mean([r['timeout'] for r in records])),
                        'mean_path_m':float(np.mean([r['path_length_m'] for r in records])),
                        'mean_spin_steps':float(np.mean([r['spin_steps'] for r in records])),
                        'mean_reward':float(np.mean([r['reward'] for r in records]))}
    return {'source':'SIMULATION_ONLY','paired_seeds':True,'seed_start':seed,
            'sim_sonar_geometry':'ASSUMED_NOT_ACTUAL_HARDWARE', 'real_robot_validated':False, **results}


class DashboardCallback(BaseCallback):
    def __init__(self,control,run,total):
        super().__init__()
        self.control,self.run,self.total=control,run,total
        self.episode_return=0.
        self.episodes=0

    def _on_step(self):
        self.episode_return+=float(self.locals['rewards'][0])
        completed=bool(self.locals['dones'][0])
        update={'kind':'RL','timesteps':self.num_timesteps,'progress':min(1.,self.num_timesteps/self.total)}
        info=self.locals['infos'][0]
        update['simulation']={k:info[k] for k in ['source','pose','goal','obstacles','bounds','scene'] if k in info}
        if completed:
            self.episodes+=1
            update.update({'episode_reward':self.episode_return,'episodes':self.episodes})
            self.episode_return=0.
        for key in ['train/loss','train/value_loss','train/policy_gradient_loss']:
            value=self.model.logger.name_to_value.get(key)
            if value is not None:
                update[key.replace('train/','')]=float(value)
        if self.n_calls%16==0 or completed or self.n_calls==1:
            def save():
                path=self.run/'resume_checkpoint.zip'
                temporary=self.run/'resume_checkpoint.tmp.zip'
                self.model.save(temporary)
                temporary.replace(path)
                return path
            self.control.poll(save,update)
        return True


def train(steps=8192,seed=42,episodes=20,resume=None,control=None,n_steps=512,max_steps=450):
    torch.set_num_threads(1)
    run = new_run('TOTET-RL-V1')
    env = TotetEnv(max_steps=max_steps)
    if control:
        control.active_run=run
    model = PPO.load(resume,env=env,device='cpu') if resume else PPO('MlpPolicy',env,device='cpu',seed=seed,
        n_steps=n_steps,batch_size=min(64,n_steps),n_epochs=5,learning_rate=3e-4,gamma=.99,
        policy_kwargs={'net_arch':[64,64]},verbose=0)
    t = time.perf_counter()
    callbacks=[CheckpointCallback(save_freq=2048,save_path=str(run/'checkpoints'),name_prefix='ppo')]
    if control:
        callbacks.append(DashboardCallback(control,run,steps))
    remaining=steps-model.num_timesteps if control and resume else steps
    if remaining<=0:
        raise ValueError('Checkpoint đã đạt mục tiêu timesteps; không tự train thêm')
    model.learn(total_timesteps=remaining,reset_num_timesteps=not bool(resume),callback=CallbackList(callbacks))
    model.save(run/'model')
    metrics = benchmark(model,episodes,max_steps=max_steps)
    metrics['training_sec'] = time.perf_counter()-t
    metrics['training_requested_steps'] = steps
    metrics['actual_total_timesteps'] = model.num_timesteps
    metrics['purpose']=control.config['purpose'] if control else 'MANUAL_OPERATOR_CLI'
    metrics['author']=control.config['author'] if control else 'OPERATOR'
    artifacts=[run/'model.zip',run/'metrics.json']
    try:
        import onnx
        import onnxruntime as ort
        class Actor(torch.nn.Module):
            def __init__(self,policy):
                super().__init__();self.policy=policy
            def forward(self,obs):
                return self.policy._predict(obs,deterministic=True).clamp(-1,1)
        actor=Actor(model.policy).eval()
        obs=torch.zeros(1,*env.observation_space.shape)
        torch.onnx.export(actor,obs,str(run/'actor.onnx'),input_names=['observation'],output_names=['action'],
                          opset_version=17,dynamo=False,dynamic_axes={'observation':{0:'batch'},'action':{0:'batch'}})
        onnx.checker.check_model(str(run/'actor.onnx'))
        opts=ort.SessionOptions();opts.intra_op_num_threads=opts.inter_op_num_threads=1
        session=ort.InferenceSession(str(run/'actor.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
        test=np.random.default_rng(seed).uniform(-1,1,(10,*env.observation_space.shape)).astype(np.float32)
        with torch.inference_mode():
            expected=actor(torch.from_numpy(test)).numpy()
        got=session.run(None,{'observation':test})[0]
        parity=float(np.abs(expected-got).max())
        if parity>1e-4:
            raise ValueError('PPO actor ONNX parity failed')
        times=[]
        for i in range(125):
            t0=time.perf_counter_ns();session.run(None,{'observation':test[:1]})
            if i>=25:times.append((time.perf_counter_ns()-t0)/1e6)
        metrics['onnx']={'status':'PASS','latency_ms_p95':float(np.percentile(times,95)),
                         'parity_max_abs':parity,'threads':1,'scope':'SIM_ACTOR_MODEL_ONLY',
                         'warning':'Observations use simulated/assumed geometry; not approved for real robot control'}
        artifacts.append(run/'actor.onnx')
    except Exception as e:
        metrics['onnx']={'status':'FAIL','error':f'{type(e).__name__}: {e}'}
    save_json(run/'metrics.json',metrics)
    artifacts+=sorted((run/'checkpoints').glob('*.zip'))
    registry(run,'TOTET-RL-V1',artifacts,
        {'seed':seed,'resume_from':str(resume) if resume else None,
         'resume_sha256':sha256(resume) if resume else None,
         'metrics':metrics,'environment':'TotetEnv v1 simulated wheels/chassis/low obstacles',
         'purpose':metrics['purpose'],'author':metrics['author'],
         'resume_semantics':'Policy/optimizer restored; environment/partial rollout reset, not bitwise continuation',
         'limits':{'forward':.10,'reverse':.08,'angular':.30}})
    print(json.dumps({'run':str(run),'ppo_success':metrics['PPO']['success_rate'],
                      'baseline_success':metrics['reactive_baseline']['success_rate']}))
    return run


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--steps',type=int,default=8192)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--episodes',type=int,default=20)
    p.add_argument('--resume',type=Path)
    a = p.parse_args()
    if a.steps<1 or a.episodes<1:
        p.error('steps and episodes must be positive')
    train(a.steps,a.seed,a.episodes,a.resume)
