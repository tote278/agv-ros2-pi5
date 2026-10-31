import sys,time,copy
from pathlib import Path
import pytest
ROOT=Path('/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/speed020_completion_073550Z/stage');sys.path[:0]=[str(ROOT/'src/pi_esp32_bridge'),str(ROOT/'src/totet_command_arbiter'),str(ROOT/'tools')]
from pi_esp32_bridge import commissioning_authorization as a

def payload(g):
 return {'version':1,'scope':'NAVIGATION_SUPERVISED','operator':'MOCK_OPERATOR','context':g.context(),
 'issued_at_unix':time.time(),'expires_at_unix':time.time()+120,'operation_mode':'NAVIGATION_AUTO','allowed_sources':['NAV2'],
 'navigation_session_id':'b'*32,'client_sha256':'c'*64,'map_sha256':'d'*64,'evidence_sha256':'e'*64,
 'control_mode':'NAVIGATION_SUPERVISED','command_profile':'NAV2_EXISTING_V1',
 'limits':{'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30},
 'acceptance':{k:True for k in ('odometry_validated','stop_under_load_verified','physical_cutoff_verified','costmap_obstacle_verified','map_environment_verified','supervised_navigation_trial')}}
def test_nav_signed_distinct_source_expiry_revoke():
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32);p=payload(g);t=a.sign_payload(p,b'X'*32)
 assert g.accept(t,scope='NAVIGATION_SUPERVISED',stationary=True,independent_stop_ready=True)
 assert g.manual_permission('NAV2') and not g.manual_permission('KEYBOARD') and not g.manual_permission('WEB')
 assert g.manual_snapshot()['operation_mode']=='NAVIGATION_AUTO';g.revoke('TEST');assert not g.manual_permission('NAV2')
 assert not g.accept(t,scope='NAVIGATION_SUPERVISED',stationary=True,independent_stop_ready=True)
@pytest.mark.parametrize('fault',['signature','expired','source','context','physical','map','client','ttl','stationary','stop'])
def test_nav_rejects_invalid(fault):
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32);p=payload(g)
 if fault=='expired':p.update(issued_at_unix=time.time()-20,expires_at_unix=time.time()-1)
 if fault=='source':p['allowed_sources']=['KEYBOARD']
 if fault=='context':p['context']['connection_epoch_nonce']='wrong'
 if fault=='physical':p['acceptance']['odometry_validated']=False
 if fault=='map':p['map_sha256']=''
 if fault=='client':p['client_sha256']=''
 if fault=='ttl':p['expires_at_unix']=time.time()+301
 t=a.sign_payload(p,b'Z'*32 if fault=='signature' else b'X'*32)
 assert not g.accept(t,scope='NAVIGATION_SUPERVISED',stationary=fault!='stationary',independent_stop_ready=fault!='stop')
