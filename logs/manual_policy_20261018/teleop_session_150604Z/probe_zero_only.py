"""Authenticated prepare/STOP only. No ARM call, key event or velocity publisher."""
import json,time,sys,urllib.request
from pathlib import Path
root=Path('/home/nhomtote/robot_ws')
sys.path.insert(0,str(root/'mobile_app/backend'))
from command_mux_client import LocalKeyboardClient
out=Path('/home/nhomtote/robot_ws/logs/manual_policy_20261018/teleop_session_150604Z/runtime_zero.json')
result={'arm_sent':False,'nonzero_sent':False,'samples':[]}
local=LocalKeyboardClient()
def sample(stage):
    s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=.15))
    m=s['control']['command_mux'];r=s['robot_safety']['status'];tx=r['stop_transaction'];a=r['manual_approval']
    assert s['control']['armed'] is False and m['armed'] is False and m['last_output']==[0.,0.]
    v={'stage':stage,'local_phase':local.last.get('grant_phase'),'grant_error':local.last.get('grant_error'),
        'phase':m['phase'],'source':m.get('active_source'),'armed':m['armed'],'output':m['last_output'],
        'ack_age':time.monotonic()-tx['last_stop_ack_mono'] if tx.get('last_stop_ack_mono') else None,
        'ack':tx.get('last_stop_ack_mono'),'start_ready':tx.get('manual_start_ready'),
        'gate_ready':s['control']['arm_gate']['ready'],'gate_reasons':s['control']['arm_gate']['reasons'],
        'scope':a.get('scope'),'profile':a.get('command_profile'),'authorized':a.get('authorized'),
        'graph_errors':m.get('graph_errors')}
    result['samples'].append(v);return v
try:
    result['open']=local.open()
    deadline=time.monotonic()+4
    while time.monotonic()<deadline:
        local.tick()
        if local.last.get('grant_phase')=='FAILED':raise RuntimeError(local.last.get('grant_error'))
        if local.last.get('grant_phase')=='READY':break
        time.sleep(.04)
    assert local.last.get('grant_phase')=='READY',local.last
    idle=time.monotonic()+6.3
    while time.monotonic()<idle:
        local.tick();time.sleep(.035)
    stale=sample('idle_more_than_6s')
    assert stale['ack_age']>5 and stale['gate_ready'] is False,stale
    result['prepare']=local.request('prepare')
    assert local.last.get('grant_phase')=='WAIT_ARM_STOP',local.last
    deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        local.tick();v=sample('waiting_fresh_stop')
        if local.last.get('grant_phase') in ('READY_ARM','FAILED'):break
        time.sleep(.055)
    assert local.last.get('grant_phase')=='READY_ARM',local.last
    final=sample('fresh_stop_ready_no_arm')
    assert final['ack']>stale['ack'] and final['start_ready'] is True,final
    assert final['authorized'] is True and final['scope']=='LOCAL_KEYBOARD' and final['profile']=='MAPPING_020_V2'
    result['authorization_stop_refresh_pass']=True
    result['motion_gate_ready']=final['gate_ready']
    result['remaining_motion_blockers']=final['gate_reasons']
    result['pass']=True
finally:
    try:local.close()
    finally:
        time.sleep(.3)
        result['released']=sample('closed')
        out.write_text(json.dumps(result,indent=2));print(json.dumps({'pass':result.get('pass',False),'last':result['samples'][-2:]}))
