"""Actual MUX semantics, fake time only; no ROS or physical motion."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path.cwd()/'src/totet_command_arbiter'))
from totet_command_arbiter.core import LeaseMux

def selected(armed=True):
 now=[10.];m=LeaseMux(lambda:now[0]);lease='a'*32
 assert m.select('NAV2',lease,1)
 now[0]+=.01;assert m.tick(healthy=True,stationary=True,stop_ack_at=now[0])==(0.,0.)
 assert m.renew('NAV2',lease,2,armed=armed)
 return now,m,lease

def test_goal1_zero_pause_5seconds_goal2_same_lease_arm():
 t,m,lease=selected();assert m.ingest('NAV2',lease,1,t[0],.1,0)
 assert m.tick(healthy=True)==(.1,0)
 t[0]+=.05;assert m.ingest('NAV2',lease,2,t[0],0.,0.)
 assert m.tick(healthy=True)==(0.,0.)
 for sequence in range(3,54):
  t[0]+=.1;assert m.renew('NAV2',lease,sequence,armed=True)
  assert m.tick(healthy=True)==(0.,0.)
  assert m.phase=='SELECTED' and m.lease_id==lease and m.armed
 assert m.ingest('NAV2',lease,3,t[0],0.,.2)
 assert m.tick(healthy=True)==(0.,.2)

@pytest.mark.parametrize('fault',['no_heartbeat_renewal','authorization_revoked','operator_stop','missing_nonzero','withdraw_arm','unarmed'])
def test_idle_session_never_bypasses_real_fault_or_expiry(fault):
 t,m,lease=selected(armed=fault!='unarmed')
 if fault=='unarmed':
  assert not m.ingest('NAV2',lease,1,t[0],.1,0);assert m.tick(healthy=True)==(0.,0.);return
 assert m.ingest('NAV2',lease,1,t[0],.1,0)
 t[0]+=.05
 if fault!='missing_nonzero':assert m.ingest('NAV2',lease,2,t[0],0.,0.)
 if fault=='no_heartbeat_renewal':t[0]+=.31
 elif fault=='missing_nonzero':t[0]+=.201;assert m.renew('NAV2',lease,3,armed=True)
 elif fault=='operator_stop':m.stop('Operator STOP')
 elif fault=='withdraw_arm':assert m.renew('NAV2',lease,3,armed=False)
 assert m.tick(healthy=fault!='authorization_revoked')==(0.,0.)
 assert m.phase=='STOPPED' and not m.armed and m.lease_id is None
 assert not m.ingest('NAV2',lease,4,t[0],.1,0)
 assert not m.renew('NAV2',lease,4,armed=True)

def test_old_nonzero_after_zero_never_runs():
 t,m,l=selected();assert m.ingest('NAV2',l,1,t[0],.1,0)
 t[0]+=.05;assert m.ingest('NAV2',l,3,t[0],0.,0.)
 assert not m.ingest('NAV2',l,2,t[0]-.01,.1,0)
 assert m.tick(healthy=True)==(0.,0.)
 assert m.phase=='STOPPED'

def test_keyboard_zero_policy_unchanged():
 now=[10.];m=LeaseMux(lambda:now[0]);l='a'*32;m.select('KEYBOARD',l,1)
 now[0]+=.01;m.tick(healthy=True,stationary=True,stop_ack_at=now[0]);m.renew('KEYBOARD',l,2,armed=True)
 m.ingest('KEYBOARD',l,1,now[0],0.,0.);now[0]+=.26;m.renew('KEYBOARD',l,3,armed=True)
 assert m.tick(healthy=True)==(0.,0.) and m.phase=='STOPPED'
