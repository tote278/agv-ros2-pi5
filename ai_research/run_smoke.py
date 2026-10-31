"""TECHNICAL_SMOKE only: tiny SIM fixtures; never official operator training.

Fixed DL36samples/1epoch; PPO first-step stop/resume then64steps/2x20-step eval.
No configurable long training. Operator uses Dashboard for official experiments.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from .common import ROOT,new_run,save_json
from .control import atomic_json


def main():
    out=new_run('TECHNICAL_SMOKE')
    results={'purpose':'TECHNICAL_SMOKE','author':'CODEX_TECHNICAL_SMOKE','source':'SIMULATION_FIXTURE',
             'official_operator_models':0,'robot_commands':0}
    env=os.environ.copy()
    for key in ['PYTHONPATH','ROS_DOMAIN_ID','RMW_IMPLEMENTATION','CYCLONEDDS_URI']:
        env.pop(key,None)
    env.update({'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
    children=[];jobs=[]
    def start(name,kind,command,resume=None):
        job=out/name;job.mkdir()
        save_json(job/'config.json',{'kind':kind,'dataset':'SIM_GENERATE','epochs':1,'seed':42,
            'batch_size':8,'steps':64,'episodes':2,'n_steps':16,'max_episode_steps':20,
            'max_seconds':20,'purpose':'TECHNICAL_SMOKE','author':'CODEX_TECHNICAL_SMOKE','resume':resume})
        atomic_json(job/'command.json',{'command':command})
        with (job/'worker.log').open('a') as log:
            p=subprocess.Popen([sys.executable,'-m','ai_research.worker','--job',str(job)],
                cwd=ROOT.parent,env=env,stdout=log,stderr=subprocess.STDOUT)
        children.append(p);jobs.append(job)
        return job,p
    def wait(job,proc,wanted):
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            file=job/'status.json'
            if file.exists():
                state=json.loads(file.read_text())
                if state['status'] in wanted:return state
                if state['status']=='FAILED':raise RuntimeError(state)
            if proc.poll() is not None:
                raise RuntimeError(f'Worker exited {proc.returncode}: {(job/"worker.log").read_text()[-2000:]}')
            time.sleep(.05)
        raise TimeoutError('Technical smoke deadline exceeded')
    try:
        dl,p=start('DL_fixture','DL','pause')
        paused=wait(dl,p,{'PAUSED'});assert Path(paused['checkpoint']).is_file()
        atomic_json(dl/'command.json',{'command':'run'})
        complete=wait(dl,p,{'COMPLETED'});p.wait(timeout=5)
        results['dl']={'status':'PASS_TECHNICAL','pause_checkpoint':paused['checkpoint'],
                       'model_run':complete['model_run'],'epochs':1,'sim_samples':36}
        rl,p=start('RL_stop_fixture','RL','stop')
        stopped=wait(rl,p,{'STOPPED'});assert Path(stopped['checkpoint']).is_file();p.wait(timeout=5)
        resume,p=start('RL_resume_fixture','RL','run',stopped['checkpoint'])
        complete=wait(resume,p,{'COMPLETED'});p.wait(timeout=5)
        results['rl']={'status':'PASS_TECHNICAL','stop_checkpoint':stopped['checkpoint'],
                       'model_run':complete['model_run'],'steps':64,'eval_episodes':2,'max_eval_steps':20}
        results['status']='PASS_TECHNICAL_NOT_MODEL_QUALITY'
    except Exception as e:
        results['status']='FAIL';results['error']=f'{type(e).__name__}: {e}'
        raise
    finally:
        for job,p in zip(jobs,children):
            if p.poll() is None:
                atomic_json(job/'command.json',{'command':'stop'})
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.terminate();p.wait(timeout=5)  # This test's own offline child only.
        save_json(out/'smoke_report.json',results)
        print(json.dumps({'run':str(out),**results}))


if __name__=='__main__':
    main()
