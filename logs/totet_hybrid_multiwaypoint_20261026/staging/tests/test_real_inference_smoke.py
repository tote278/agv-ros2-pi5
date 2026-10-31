"""Opt-in single prediction only; not part of normal unit suite or any ROS process."""
def main():
    import os,sys,json,time
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).parents[1]))
    os.nice(max(0,19-os.nice(0)));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    from hybrid_ai.inference import IsolatedInference,ppo_worker
    root=Path('/home/nhomtote/totet_ai_lab/totet_nav_ai_v1')
    model=root/'checkpoints/classroom_v2_recovery/A_20261026T032227_418875Z/349984_best_20261026T032644_957732Z/model.zip'
    expected='8da2565126bde1dffd8d31c42539b0342007cdf2b24360a0ceeca746f9414489'
    worker=IsolatedInference(ppo_worker,(str(model),expected),startup=15.)
    start=time.monotonic()
    try:action=worker.predict([0.]*85,timeout=.1)
    finally:worker.close()
    result={'label':'TECHNICAL_SMOKE_ONLY','predictions':1,'input':'synthetic zero85D, NOT real scan','action':action,'latency_upper_ms_including_cleanup':(time.monotonic()-start)*1000,'model_sha256':expected,'production_ros_nodes_created':0,'grants_motion':False}
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
