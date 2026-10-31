"""Dashboard/API/control tests: subprocess mocked, no official training."""
import json
from pathlib import Path
import threading
import time
import numpy as np
import pytest
from ai_research import dashboard
from ai_research.control import TrainingControl,TrainingStopped,atomic_json
from ai_research.common import save_json


@pytest.fixture
def manager(tmp_path,monkeypatch):
    monkeypatch.setattr(dashboard,'ROOT',tmp_path)
    (tmp_path/'datasets').mkdir()
    (tmp_path/'runs').mkdir()
    return dashboard.JobManager()


def test_dashboard_idle_does_not_start(manager,monkeypatch):
    monkeypatch.setattr(dashboard.subprocess,'Popen',lambda *a,**kw:pytest.fail('Unexpected spawn'))
    assert manager.jobs()==[] and manager.models()==[]


@pytest.mark.parametrize('raw',[{}, {'kind':'RL'}, {'operator_confirmed':True,'kind':'BAD'},
                                {'operator_confirmed':True,'kind':'DL','epochs':0},
                                {'operator_confirmed':True,'kind':'RL','max_seconds':100000},
                                {'operator_confirmed':True,'kind':'DL','dataset':'../../etc/passwd'}])
def test_config_invalid_no_train(manager,raw):
    with pytest.raises((ValueError,KeyError)):
        manager.configure(raw)


def test_dataset_1_session_blocked(manager,tmp_path):
    p=tmp_path/'datasets'/'one.npz'
    np.savez(p,x=np.ones((3,2,144),np.float32),y=np.zeros((3,12)),sessions=np.array(['a']*3))
    assert dashboard.dataset_summary(p)['split_ready'] is False
    with pytest.raises(ValueError,match='>=3'):
        manager.configure({'operator_confirmed':True,'kind':'DL','dataset':'datasets/one.npz'})


def test_spawn_only_offline_worker_and_no_autoresume(manager,monkeypatch):
    calls=[]
    class Fake:
        def poll(self):return None
    def popen(args,**kw):
        calls.append((args,kw));return Fake()
    monkeypatch.setattr(dashboard.subprocess,'Popen',popen)
    j=manager.start({'operator_confirmed':True,'kind':'RL','steps':16})
    assert len(calls)==1 and calls[0][0][1:3]==['-m','ai_research.worker']
    assert 'ROS_DOMAIN_ID' not in calls[0][1]['env'] and 'PYTHONPATH' not in calls[0][1]['env']
    with pytest.raises(ValueError,match='phiên'):
        manager.start({'operator_confirmed':True,'kind':'RL'})
    assert manager.action(j['id'],'pause')['status']=='PAUSING'
    assert manager.action(j['id'],'stop')['status']=='STOPPING'
    assert len(calls)==1


def test_resume_stopped_requires_checkpoint(manager,tmp_path):
    jid='20261012_abcd';p=tmp_path/'jobs'/jid;p.mkdir()
    save_json(p/'status.json',{'status':'STOPPED','metrics':{},'checkpoint':None})
    with pytest.raises(ValueError,match='checkpoint'):
        manager.action(jid,'resume')


def test_job_path_traversal(manager):
    with pytest.raises(ValueError):manager.job('../../etc')


def test_cooperative_pause_resume_then_stop_checkpoint(tmp_path):
    save_json(tmp_path/'config.json',{'purpose':'TEST_FIXTURE','author':'TEST','max_seconds':30})
    atomic_json(tmp_path/'command.json',{'command':'pause'})
    control=TrainingControl(tmp_path)
    writes=[];errors=[]
    def checkpoint():
        p=tmp_path/'checkpoint.bin';p.write_bytes(b'fixture');writes.append(str(p));return p
    def work():
        try:control.poll(checkpoint,{'loss':.25})
        except Exception as e:errors.append(e)
    t=threading.Thread(target=work);t.start()
    deadline=time.monotonic()+2
    while not (tmp_path/'status.json').exists() or json.loads((tmp_path/'status.json').read_text())['status']!='PAUSED':
        if time.monotonic()>deadline:pytest.fail('Did not checkpoint/pause')
        time.sleep(.01)
    assert len(writes)==1
    atomic_json(tmp_path/'command.json',{'command':'run'})
    t.join(2);assert not t.is_alive() and not errors
    atomic_json(tmp_path/'command.json',{'command':'stop'})
    with pytest.raises(TrainingStopped):control.poll(checkpoint)
    assert json.loads((tmp_path/'status.json').read_text())['status']=='STOPPED'
    assert len(writes)==2


def test_time_budget_checkpoints(tmp_path):
    save_json(tmp_path/'config.json',{'purpose':'TEST_FIXTURE','author':'TEST','max_seconds':0})
    atomic_json(tmp_path/'command.json',{'command':'run'})
    c=TrainingControl(tmp_path)
    with pytest.raises(TrainingStopped):c.poll(lambda:tmp_path/'fixture.ckpt')
    assert json.loads((tmp_path/'status.json').read_text())['metrics']['stop_reason']=='TIME_BUDGET'


def test_atomic_status_multiwriter(tmp_path):
    target=tmp_path/'state.json'
    errors=[]
    def writer(value):
        try:
            for _ in range(30):atomic_json(target,{'value':value})
        except Exception as e:errors.append(e)
    a=threading.Thread(target=writer,args=(1,));b=threading.Thread(target=writer,args=(2,))
    a.start();b.start();a.join();b.join()
    assert not errors and json.loads(target.read_text())['value'] in {1,2}
    assert list(tmp_path.glob('*.tmp'))==[]


def test_dl_resume_does_not_extend_finished_target(tmp_path,monkeypatch):
    import torch
    from types import SimpleNamespace
    from ai_research import dl
    from ai_research.common import sha256
    data=tmp_path/'fixture.npz'
    y=np.zeros((12,12),np.float32);y[:,0]=1
    np.savez(data,x=np.ones((12,2,144),np.float32),y=y,sessions=np.array(['a','b','c']*4))
    model=dl.RiskCNN();opt=torch.optim.Adam(model.parameters(),lr=.003)
    checkpoint=tmp_path/'resume.pt'
    torch.save({'dataset_sha256':sha256(data),'seed':42,'model':model.state_dict(),
                'optimizer':opt.state_dict(),'epoch':15},checkpoint)
    run=tmp_path/'output';run.mkdir();monkeypatch.setattr(dl,'new_run',lambda kind:run)
    with pytest.raises(ValueError,match='đã đạt'):
        dl.train(data,epochs=15,resume=checkpoint,control=SimpleNamespace())


def test_rl_resume_does_not_extend_finished_target(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from ai_research import rl
    fake=SimpleNamespace(num_timesteps=64)
    monkeypatch.setattr(rl.PPO,'load',lambda *a,**k:fake)
    run=tmp_path/'output';run.mkdir();monkeypatch.setattr(rl,'new_run',lambda kind:run)
    with pytest.raises(ValueError,match='đã đạt'):
        rl.train(steps=64,resume='fixture.zip',control=SimpleNamespace())
