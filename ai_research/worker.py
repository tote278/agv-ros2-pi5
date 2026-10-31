"""Dashboard-owned offline worker. No ROS imports or robotics connections."""
import argparse
import json
from pathlib import Path
import traceback
from .control import TrainingControl,TrainingStopped


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--job',type=Path,required=True)
    a=p.parse_args()
    control=TrainingControl(a.job)
    config=control.config
    control.update('STARTING')
    try:
        dataset=config.get('dataset')
        if config['kind']=='DL':
            from .dl import train,simulated_dataset
            if dataset=='SIM_GENERATE':
                dataset=a.job/'simulated_scans.npz'
                simulated_dataset(dataset,sessions=3 if config['purpose']=='TECHNICAL_SMOKE' else 15,
                                  per_session=12 if config['purpose']=='TECHNICAL_SMOKE' else 160,
                                  seed=config['seed'])
            run=train(dataset,epochs=config['epochs'],seed=config['seed'],resume=config.get('resume'),
                      control=control,batch_size=config['batch_size'])
        else:
            from .rl import train
            run=train(config['steps'],config['seed'],config['episodes'],config.get('resume'),
                      control=control,n_steps=config['n_steps'],max_steps=config['max_episode_steps'])
        control.active_run=run
        control.update('COMPLETED',{'progress':1.,'result_run':str(run)})
    except TrainingStopped:
        pass  # STOPPED and checkpoint were persisted before raising.
    except Exception as e:
        control.update('FAILED',{'error':f'{type(e).__name__}: {e}'})
        (a.job/'error.log').write_text(traceback.format_exc())
        raise


if __name__=='__main__':
    main()
