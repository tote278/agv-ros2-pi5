"""Offline replay of observed counter pairs; no Node, serial or ROS publication.

Current per-TEL uptime is not exposed: use recorded HOST receive time for dt.
This validates the >100 tick decision, not firmware speed or calibrated odometry.
"""
import json
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from pi_esp32_bridge.cmd_vel_uart import CmdVelUART
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
out=Path(__file__).parent
rows=[json.loads(x) for x in (out/'live_events.jsonl').open()]
left=[r for r in rows if r['topic']=='/encoder_left_raw']
right=[r for r in rows if r['topic']=='/encoder_right_raw']
warning=[];poses=[]
clock=[left[0]['t_mono']]
n=NS(previous_encoder_left=None,previous_encoder_right=None,previous_sample_time=None,
     previous_uptime_ms=None,max_tick_jump=100,left_sign=1,right_sign=-1,cpr_left=747.8,
     cpr_right=749.2,wheel_radius=.034,wheel_separation=.218,x=0.,y=0.,theta=0.)
n.get_logger=lambda:NS(warning=warning.append)
n.publish_odometry=lambda v,w:poses.append((v,w))
n.reset_encoder_baseline=lambda l,r,t,u:CmdVelUART.reset_encoder_baseline(n,l,r,t,u)
with patch('pi_esp32_bridge.cmd_vel_uart.time.monotonic',lambda:clock[0]):
 for a,b in zip(left,right):
  clock[0]=a['t_mono']
  CmdVelUART.update_odometry(n,a['value'],b['value'])
actual=[r['value']['msg'] for r in rows if r['topic']=='/rosout' and 'Encoder counter discontinuity detected' in r['value']['msg']]
assert warning==actual, 'Offline >100 decision differs from observed Bridge warnings'
# The sampled RPM, not the warning text, determines stationary. Never force true.
rpml=[r for r in rows if r['topic']=='/wheel_rpm_left']
sample={'at':10.,'safety_stop':True,'pwm_left':0,'pwm_right':0,'rpm_left':rpml[-1]['value'],'rpm_right':0.}
g=NS(_commissioning_stationary=sample,_stop_confirmation_pending=False)
with patch('pi_esp32_bridge.cmd_vel_usb.time.monotonic',lambda:10.01):
 stationary=CmdVelUSB.commissioning_stationary_verified(g)
assert stationary is False
result={'offline_replay':'PASS','warning_match_count':len(warning),
 'observed_warning_count':len(actual),'stationary_evaluation':stationary,
 'last_rpm_left':sample['rpm_left'],'sample_origin':'LIVE_ROS recorded; host receipt dt, no current raw TEL uptime',
 'no_node_or_serial_or_motion':True,'calibration_or_threshold_changed':False}
(out/'replay_result.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
