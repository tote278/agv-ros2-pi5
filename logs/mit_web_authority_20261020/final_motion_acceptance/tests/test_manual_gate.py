import time,copy,json
from types import SimpleNamespace as NS
import pytest
import agv_mobile_api as api
from pi_esp32_bridge import commissioning_authorization as a
from commissioning_operator_approval import local_keyboard_session_payload

def local_snapshot(rig):
 r,g,s,rs,m,calls,proof,private=rig
 ident='b'*32;token='LOCAL_KEYBOARD:'+ident
 r.source_owner=token;r.source_selection_live=lambda:True
 r.operator_commands_enabled=lambda _:True
 # Minimal signature-valid LOCAL receipt, fake operator key and transport only.
 import os
 p=local_keyboard_session_payload(g.context(),{'uid':os.geteuid(),'pid':123,'start_ticks':'456','tty':'/dev/pts/99'},ident)
 assert g.accept(a.sign_payload(p,b'X'*32),scope='LOCAL_KEYBOARD',stationary=False,independent_stop_ready=True)
 rs.update(manual_approval=g.manual_snapshot(),motion_permitted=True)
 rs['stop_transaction'].update(manual_start_ready=True,navigation_start_ready=False)
 m.update(phase='SELECTED',active_source='KEYBOARD',healthy=True,motion_authorized=True)
 s.update(control={'command_mux':m},safety_available=True,stop_status={'state':'IDLE'})
 r.local_keyboard={'ident':ident,'token':token}
 return r,g,s,rs,m

def test_keyboard_selected_manual_gate_does_not_depend_on_local_registry(rig):
 r,g,s,rs,m=local_snapshot(rig)
 r.local_keyboard=None # Browser-selected KEYBOARD or session registry already gone.
 gate=r.arm_gate(s)
 codes={c['code'] for c in gate['checks']}
 assert 'NAVIGATION_AUTHORIZATION' not in codes and 'ODOMETRY_UNVERIFIED' not in codes
 assert 'MANUAL_APPROVAL' in codes
 assert gate['operation_mode']=='MAPPING_MANUAL'
 # A gone local owner stays denied, but for its actual manual authority failure.
 assert not gate['ready'] and any(c['code']=='MANUAL_APPROVAL' and c['state']=='FAIL' for c in gate['checks'])

def test_authorized_keyboard_ready_and_expired_ack_only_stop_blocker(rig):
 r,g,s,rs,m=local_snapshot(rig)
 assert r.arm_gate(s)['ready']
 rs['stop_transaction']['manual_start_ready']=False
 rs['stop_transaction']['last_stop_ack_mono']=time.monotonic()-6
 failed={c['code'] for c in r.arm_gate(s)['checks'] if c['state']=='FAIL'}
 assert failed=={'UART_STOP_PROOF'}
 rs['stop_transaction'].update(manual_start_ready=True,last_stop_ack_mono=time.monotonic(),last_stop_sent_mono=time.monotonic()-.01)
 assert r.arm_gate(s)['ready']

def test_navigation_stack_without_source_has_no_fake_nav2_acceptance_failure(rig):
 r,g,s,rs,m,calls,proof,private=rig
 s['control']={'command_mux':m}
 gate=r.arm_gate(s);codes={c['code'] for c in gate['checks']}
 assert 'NAVIGATION_AUTHORIZATION' not in codes and 'ODOMETRY_UNVERIFIED' not in codes
 assert not gate['ready']

def test_manual_supervised_keyboard_on_nav_stack_without_local_registry(rig):
 r,g,s,rs,m=local_snapshot(rig)
 r.local_keyboard=None
 rs['manual_approval'].update(scope='MANUAL_SUPERVISED',command_profile='MAPPING_020_V1',acceptance_stage='INITIAL_TRIAL',operator_stationary_observed=True,odometry_trusted=False,limits={'linear_m_s':.2,'reverse_m_s':.03,'angular_rad_s':.05})
 assert r.manual_motion_ready(s)
 gate=r.arm_gate(s);assert gate['ready']

def test_nav2_still_requires_its_own_receipt(rig):
 r,g,s,rs,m=local_snapshot(rig);m['active_source']='NAV2';r.local_keyboard=None
 gate=r.arm_gate(s);failed={c['code'] for c in gate['checks'] if c['state']=='FAIL'}
 assert 'NAVIGATION_AUTHORIZATION' in failed and 'ODOMETRY_UNVERIFIED' in failed

def test_full_local_arm_gate_fake_transport_only(rig):
 r,g,s,rs,m=local_snapshot(rig);token=r.source_owner
 r.operator_owner_valid=lambda t:t==token;r.control_connections={'local':{'token':token,'ping':time.monotonic(),'kind':'LOCAL_KEYBOARD'}}
 r.bridge.acknowledge_control=lambda:api.RosBridge.acknowledge_control(NS(snapshot=lambda:s))
 req=api.ArmRequest(confirmed=True,connection_id='local',command_epoch=r.command_epoch)
 result=r.arm_control(req,token,local_terminal=True)
 assert result['armed'] and r.arm_owner==token and m['last_output']==[0.,0.]
 assert not any(c['code']=='NAVIGATION_AUTHORIZATION' for c in r.arm_gate(s)['checks'])

def test_web010_pin_stop_authorize_select_arm_release_in_nav_fake_only(rig):
 import mit_sessions as sessions
 from fastapi.testclient import TestClient
 r,g,s,rs,m,calls,proof,private=rig
 s.update(control={'command_mux':m},safety_available=True,stop_status={'state':'IDLE'})
 r.operator_owner_valid=lambda t:t=='MOCK_PIN'
 r.bridge.acknowledge_control=lambda:api.RosBridge.acknowledge_control(NS(snapshot=lambda:s))
 client=TestClient(r.test_app);header={'X-AGV-Token':'MOCK_PIN'}
 reply=client.post('/api/v1/control/web_authority',headers=header,json={'action':'acquire','connection_id':'link','command_epoch':r.command_epoch,'command_profile':'WEB_MAPPING_010_V1'})
 assert reply.status_code==200,reply.text
 proof();rs['stop_transaction']['manual_start_ready']=True
 for _ in range(5):sessions.advance_web(r)
 assert m['active_source']=='WEB' and r.web_manual['phase']=='READY'
 assert g.manual_snapshot()['command_profile']=='WEB_MAPPING_010_V1'
 assert not g.manual_velocity_allowed(.20,0)
 reply=client.post('/api/v1/control/arm',headers=header,json={'confirmed':True,'physical_stop_released':True,'connection_id':'link','command_epoch':r.command_epoch})
 assert reply.status_code==200,reply.text
 assert r.arm_owner=='MOCK_PIN' and m['last_output']==[0.,0.]
 sessions.web_release(r,'MOCK_RELEASE');proof()
 for _ in range(3):sessions.advance_web(r)
 assert r.web_manual is None and r.source_owner is None and r.arm_owner is None

def test_stale_web_ack_refresh_same_owner_without_reissuing_receipt(rig):
 import mit_sessions as sessions
 from fastapi.testclient import TestClient
 r,g,s,rs,m,calls,proof,private=rig
 s.update(control={'command_mux':m},safety_available=True,stop_status={'state':'IDLE'})
 r.operator_owner_valid=lambda t:t=='MOCK_PIN';r.operator_commands_enabled=lambda _:True
 r.bridge.acknowledge_control=lambda:api.RosBridge.acknowledge_control(NS(snapshot=lambda:s))
 client=TestClient(r.test_app);h={'X-AGV-Token':'MOCK_PIN'}
 assert client.post('/api/v1/control/web_authority',headers=h,json={'action':'acquire','connection_id':'link','command_epoch':r.command_epoch}).status_code==200
 proof();rs['stop_transaction']['manual_start_ready']=True
 for _ in range(5):sessions.advance_web(r)
 receipt_before=(private/'motion_approval.json').read_bytes();deadline_before=r.web_manual['expires']
 rs['stop_transaction'].update(manual_start_ready=False,last_stop_ack_mono=time.monotonic()-6)
 def select(source):
  calls.append('SAME_SOURCE_STOP_ACK');assert source=='WEB'
  proof();rs['stop_transaction']['manual_start_ready']=True
  r.web_manual['phase']='READY';return True,'MOCK fresh ACK'
 r.bridge.select_command_source=select
 response=client.post('/api/v1/control/arm',headers=h,json={'confirmed':True,'physical_stop_released':True,'connection_id':'link','command_epoch':r.command_epoch})
 assert response.status_code==200,response.text
 assert 'SAME_SOURCE_STOP_ACK' in calls and (private/'motion_approval.json').read_bytes()==receipt_before
 assert r.web_manual['expires']==deadline_before

def test_local_prepare_refreshes_expired_stop_without_arm_or_old_motion(rig,monkeypatch):
 r,g,s,rs,m=local_snapshot(rig);ident=r.local_keyboard['ident'];token=r.local_keyboard['token']
 identity={'uid':0,'pid':123,'start_ticks':'456','tty':'/dev/pts/99','nonce':'MOCK_ONLY'}
 r.local_keyboard.update(identity=identity,sequence=0,expires=time.monotonic()+60,grant_phase='READY',grant_context=g.context())
 r.source_connection=ident;r.control_connections[ident]={'token':token,'ping':time.monotonic(),'kind':'LOCAL_KEYBOARD'}
 r.operator_owner_valid=lambda _:True;r._local_terminal_valid=lambda _:True
 monkeypatch.setattr(api,'verify_local_keyboard',lambda *args:{**identity,'action':'prepare','session_id':ident,'sequence':1})
 rs['stop_transaction'].update(manual_start_ready=False,last_stop_ack_mono=time.monotonic()-6)
 def select(source):
  assert source=='KEYBOARD';now=time.monotonic()
  rs['stop_transaction'].update(manual_start_ready=True,last_stop_sent_mono=now-.01,last_stop_ack_mono=now)
  return True,'MOCK current-sequence ACK'
 r.bridge.select_command_source=select
 reply=r.local_keyboard_action({})
 assert reply['grant_phase']=='WAIT_ARM_STOP' and not reply['armed']
 r.advance_local_keyboard()
 assert r.local_keyboard['grant_phase']=='READY_ARM' and r.arm_gate(s)['ready']
 assert r.arm_owner is None and m['armed'] is False and m['last_output']==[0.,0.]
