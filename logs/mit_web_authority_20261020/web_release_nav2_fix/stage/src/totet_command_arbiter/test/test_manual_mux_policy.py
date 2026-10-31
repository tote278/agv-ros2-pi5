"""SYNTHETIC_TEST_ONLY health checks; no ROS node/publishers."""
import time
from types import SimpleNamespace as NS
import pytest
from totet_command_arbiter.node import CommandArbiter


def rig():
 n=object.__new__(CommandArbiter);n.key=b'S'*32;n.guard_at=time.monotonic();n.graph=lambda:[]
 n.authority_context={k:'TEST_ONLY_'+k for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')}
 n.mux=NS(source='KEYBOARD',pending=None)
 n.guard={'ultrasonic_role':'OPTIONAL_TELEMETRY','context':n.authority_context.copy(),'motion_permitted':True,
  'manual_approval':{'scope':'MANUAL_SUPERVISED','operation_mode':'MAPPING_MANUAL','authorized':True,'allowed_sources':['KEYBOARD']},
  'core_telemetry_fresh':True,'command_boundary':{'require_arbiter':True,'owner_fault':False},
  'uart':{'command_protocol':'R1','stop_confirmation_pending':False},
  'stop_transaction':{'stationary_verified':False,'last_stop_ack_mono':time.monotonic()-.01}}
 return n


def test_manual_mux_accepts_motion_without_sonar_or_stationary_running():
 n=rig();healthy,stationary,ack=n.health();assert healthy and not stationary and ack is not None


@pytest.mark.parametrize('fault',['approval','nav2','binding','stale','core','owner','ack','scope'])
def test_manual_mux_keeps_real_motion_conditions(fault):
 n=rig()
 if fault=='approval':n.guard['manual_approval']['authorized']=False
 if fault=='nav2':n.mux.source='NAV2'
 if fault=='binding':n.authority_context={}
 if fault=='stale':n.guard_at-=1.
 if fault=='core':n.guard['core_telemetry_fresh']=False
 if fault=='owner':n.guard['command_boundary']['owner_fault']=True
 if fault=='ack':n.guard['uart']['stop_confirmation_pending']=True
 if fault=='scope':n.guard['manual_approval']['scope']='MOTION_TEST'
 assert not n.health()[0]


@pytest.mark.parametrize('event',['priority_stop','input_timeout','lease_timeout'])
def test_manual_mux_stop_paths_disarm_and_clear_the_cached_frame(event):
 from totet_command_arbiter.core import LeaseMux
 clock=[10.];m=LeaseMux(lambda:clock[0]);assert m.select('KEYBOARD','a'*32,1)
 m.tick(healthy=True,stationary=True,stop_ack_at=10.)
 assert m.renew('KEYBOARD','a'*32,2,armed=True)
 assert m.ingest('KEYBOARD','a'*32,1,10.,.01,0.)
 assert m.tick(healthy=True)==(.01,0.)
 if event=='priority_stop':m.stop('Priority STOP')
 if event=='input_timeout':
  clock[0]=10.26;assert m.renew('KEYBOARD','a'*32,3,armed=True)
 if event=='lease_timeout':clock[0]=10.31
 assert m.tick(healthy=True)==(0.,0.) and not m.armed and m.frame is None


@pytest.mark.parametrize('sources',[['KEYBOARD','NAV2'],['KEYBOARD','KEYBOARD'],None,{},True])
def test_manual_mux_rejects_malformed_or_overbroad_source_scope(sources):
 n=rig();n.guard['manual_approval']['allowed_sources']=sources
 assert not n.health()[0]
