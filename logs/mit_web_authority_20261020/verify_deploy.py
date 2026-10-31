#!/usr/bin/env python3
"""Read-only pre-deploy gate. Does NOT deploy, restart, STOP, ARM or issue receipts."""
import hashlib,json,math,time,urllib.request
from pathlib import Path
BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[1]
manifest=json.loads((BASE/'manifest.json').read_text())
errors=[]
for rel,hashes in manifest.items():
 for location,expected in ((ROOT/rel,hashes['before']),(BASE/'staging'/rel,hashes['candidate'])):
  if hashlib.sha256(location.read_bytes()).hexdigest()!=expected:errors.append('SHA_CHANGED: '+str(location))
try:
 s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=3))
 c=s.get('control') or {};m=c.get('command_mux') or {};robot=s.get('robot_safety') or {};r=robot.get('status') or {}
 tx=r.get('stop_transaction') or {};uart=r.get('uart') or {};ack=tx.get('last_stop_ack_mono');sent=tx.get('last_stop_sent_mono')
 checks={'ROS_READY':s.get('ros_ready') is True,'MAPPING':s.get('mode')=='MAPPING',
 'DISARMED_ZERO':c.get('armed') is False and m.get('armed') is False and m.get('last_output')==[0.,0.],
 'MUX_IDLE':m.get('available') is True and m.get('active_source') is None and m.get('requested_source') is None and not m.get('graph_errors'),
 'CORE_FRESH':robot.get('fresh') is True and r.get('core_telemetry_fresh') is True,
 'STOP_ACK':all(type(x) in (int,float) and math.isfinite(x) for x in (sent,ack)) and 0<sent<=ack<=time.monotonic() and time.monotonic()-ack<=5 and uart.get('stop_confirmation_pending') is False}
 errors.extend(k for k,v in checks.items() if not v)
except Exception as e:errors.append('API_READ_FAILED: '+str(e))
print(json.dumps({'read_only':True,'ready_for_operator_deploy_review':not errors,'blockers':errors},indent=2))
raise SystemExit(bool(errors))
