"""Cooperative training controls: checkpoint before pause/stop, no unsafe signals."""
import json
import os
from pathlib import Path
import secrets
import time
from .common import save_json


class TrainingStopped(Exception):
    pass


def atomic_json(path,value):
    path=Path(path)
    # Manager and worker may update the same status concurrently. Unique temporary
    # names prevent one process replacing/deleting the other's in-flight file.
    temp=path.with_name(path.name+f'.{os.getpid()}.{secrets.token_hex(6)}.tmp')
    save_json(temp,value)
    os.replace(temp,path)


class TrainingControl:
    def __init__(self,job_dir):
        self.job=Path(job_dir)
        self.started=time.monotonic()
        self.metrics={}
        self.checkpoint=None
        self.active_run=None
        self.paused_seconds=0.
        self.config=json.loads((self.job/'config.json').read_text())

    def update(self,status,metrics=None):
        if metrics:
            self.metrics.update(metrics)
        self.metrics['wall_elapsed_sec']=time.monotonic()-self.started
        atomic_json(self.job/'status.json',{'status':status,'pid':os.getpid(),
            'heartbeat_unix_sec':time.time(),'metrics':self.metrics,'checkpoint':self.checkpoint,
            'model_run':str(self.active_run) if self.active_run else None,
            'purpose':self.config['purpose'],'author':self.config['author']})

    def poll(self,save_checkpoint,metrics=None):
        self.update('RUNNING',metrics)
        active_elapsed=time.monotonic()-self.started-self.paused_seconds
        deadline=active_elapsed>self.config.get('max_seconds',3600)
        command=json.loads((self.job/'command.json').read_text()).get('command','stop')
        if deadline or command in {'pause','stop'}:
            checkpoint=save_checkpoint()
            self.checkpoint=str(Path(checkpoint).resolve())
            if deadline or command=='stop':
                self.update('STOPPED',{'stop_reason':'TIME_BUDGET' if deadline else 'USER_STOP'})
                raise TrainingStopped()
            self.update('PAUSED')
            began=time.monotonic()
            while command=='pause':
                time.sleep(.2)
                self.update('PAUSED')
                command=json.loads((self.job/'command.json').read_text()).get('command','stop')
            self.paused_seconds+=time.monotonic()-began
            if command=='stop':
                self.update('STOPPED',{'stop_reason':'USER_STOP_WHILE_PAUSED'})
                raise TrainingStopped()
            self.update('RUNNING')
        if metrics:
            with (self.job/'metrics.jsonl').open('a') as f:
                f.write(json.dumps({'unix_sec':time.time(),**self.metrics},allow_nan=False)+'\n')
