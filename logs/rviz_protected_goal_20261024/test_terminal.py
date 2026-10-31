import importlib.util
from pathlib import Path
import pytest
P=Path.cwd()/'tools/rviz_nav2_supervisor.py'

def load():
 spec=importlib.util.spec_from_file_location('rviz_terminal_test',P);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

class Transport:
 def __init__(self):self.calls=[];self.connected=True;self.arm=False;self.reject=False
 def api(self,path,body=None):
  self.calls.append((path,body))
  if path.endswith('/control/state'):return {'command_epoch':4,'connection_id':'TEST_LINK','arm_owned':self.arm,'web_authority':{'owned':True,'ready':True,'phase':'READY','source':'NAV2'}}
  if path.endswith('/rviz/proposal'):return {'proposal':{'proposal_id':'TEST_TARGET','x':.1,'y':.2,'yaw_deg':0},'direct_route_isolated':True}
  if path.endswith('/rviz/preview'):return {'valid':True,'preview_id':'TEST_PREVIEW','points':[{'x':.1,'y':.2,'yaw_deg':0,'wait_sec':0}],'path':[{},{}],'length_m':.3}
  if '/readiness' in path:return {'ready':True}
  if path.endswith('/arm'):self.arm=True;return {'armed':True,'ok':True}
  if path.endswith('/nav/goal'):
   if self.reject:raise RuntimeError('MOCK_REVOKED')
   return {'ok':True,'message':'MOCK goal accepted'}
  return {'ok':True}

def test_operator_preview_arm_goal_once_no_autorun():
 m=load();t=Transport();s=m.Supervisor(t,lambda _: 'ARM',lambda *_:None)
 s.preview();assert not any(p.endswith('/arm') or p.endswith('/nav/goal') for p,b in t.calls)
 with pytest.raises(RuntimeError):s.go()
 s.arm();assert not any(p.endswith('/nav/goal') for p,b in t.calls)
 s.go();assert sum(p.endswith('/nav/goal') for p,b in t.calls)==1
 with pytest.raises(RuntimeError):s.go()

def test_loss_or_rejection_never_retries_goal():
 m=load();t=Transport();s=m.Supervisor(t,lambda _: 'ARM',lambda *_:None)
 s.preview();s.arm();t.reject=True
 with pytest.raises(RuntimeError):s.go()
 with pytest.raises(RuntimeError):s.go()
 assert sum(p.endswith('/nav/goal') for p,b in t.calls)==1
 t.connected=False
 with pytest.raises(RuntimeError):s.arm()

def test_quit_closes_owner_socket_without_waiting_http():
 m=load();s=m.Session('http://MOCK_ONLY');s.connected=True;closed=[]
 s.socket=type('Socket',(),{'close':lambda self:closed.append(True)})()
 def forbidden(*args,**kwargs):raise AssertionError('Quit must not wait for a potentially hung HTTP request')
 s.api=forbidden;s.close()
 assert closed and s.stop_event.is_set() and not s.connected and s.token is None
