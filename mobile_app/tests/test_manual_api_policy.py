"""SYNTHETIC_TEST_ONLY API policy; no live server, PIN or ROS startup."""
import copy
import pytest
from fastapi import HTTPException
from test_mapping_control_modes import rig
from agv_mobile_api import RosBridge


def manual_rig():
 r,s=rig();old=s['ultrasonic']['guard'];s['ultrasonic']={'guard_fresh':False,'guard':None}
 s['robot_safety']={'fresh':True,'status':{'ultrasonic_role':'OPTIONAL_TELEMETRY','motion_permitted':True,
  'core_telemetry_fresh':True,'manual_approval':{'authorized':True,'scope':'MANUAL_SUPERVISED',
  'operation_mode':'MAPPING_MANUAL','allowed_sources':['WEB','KEYBOARD']},
  'uart':old['uart'],'stop_transaction':old['stop_transaction'],'command_boundary':old['command_boundary']}}
 return r,s


def test_manual_api_admission_no_sonar_or_commissioning_requirement():
 r,s=manual_rig();g=r.arm_gate(s);assert g['ready'],g
 assert not {x['code'] for x in g['checks']}&{'COMMISSIONING','SENSOR_RELEASE','INDEPENDENT_STOP'}
 assert not r.motion_enabled


@pytest.mark.parametrize('fault',['approval','fresh','scope','nav2','ack','stationary','physical','pwm'])
def test_manual_api_denies_missing_real_admission_conditions(fault):
 r,s=manual_rig();g=s['robot_safety']['status']
 if fault=='approval':g['manual_approval']['authorized']=False
 if fault=='fresh':s['robot_safety']['fresh']=False
 if fault=='scope':g['manual_approval']['operation_mode']='NAVIGATION_AUTO'
 if fault=='nav2':s['control']['command_mux']['active_source']='NAV2';s['mode']='NAVIGATION'
 if fault=='ack':g['uart']['stop_confirmation_pending']=True
 if fault=='stationary':g['stop_transaction']['stationary_verified']=False
 if fault=='physical':s['hardware_stop']=True
 if fault=='pwm':s['esp32']['telemetry']['pwm_left']['value']=110
 assert not r.arm_gate(s)['ready']


def test_manual_ack_uses_general_transport_proof_never_sonar_service():
 r,s=manual_rig();r.bridge.snapshot=lambda:s
 r.bridge.acknowledge_ultrasonic=lambda:(_ for _ in ()).throw(AssertionError('sonar ACK dependency'))
 assert r.bridge.acknowledge_control()
 s['robot_safety']['fresh']=False;assert not r.bridge.acknowledge_control()


def test_manual_arm_endpoint_uses_no_ultrasonic_ack(monkeypatch):
 import time
 from fastapi.testclient import TestClient
 from agv_mobile_api import create_app
 app=create_app(mock=False,start_runtime=False);r=app.state.runtime;_,s=manual_rig()
 r.config['safety']['live_commands_enabled']=True;r.auth.configured=lambda:True
 token='SYNTHETIC_TEST_ONLY';r.auth.valid=lambda value:value==token
 r.control_connections={'TEST_LINK':{'token':token,'ping':time.monotonic()}}
 r.status=lambda:s;r.bridge.snapshot=lambda:s
 r.bridge.acknowledge_ultrasonic=lambda:(_ for _ in ()).throw(AssertionError('Sonar ACK bypass'))
 with TestClient(app) as client:
  response=client.post('/api/v1/control/arm',headers={'x-agv-token':token},json={
   'confirmed':True,'physical_stop_released':True,'connection_id':'TEST_LINK','command_epoch':r.command_epoch})
 assert response.status_code==200,response.text
 assert r.arm_owner==token  # Only in-memory ASGI fixture; no ROS or live server.


def test_manual_running_policy_does_not_require_stationary_but_stale_is_denied():
 r,s=manual_rig();s['robot_safety']['status']['stop_transaction']['stationary_verified']=False
 assert r.manual_motion_ready(s)
 s['robot_safety']['fresh']=False;assert not r.manual_motion_ready(s)


@pytest.mark.parametrize('field',['robot','status','approval','uart','boundary','transaction'])
def test_manual_api_malformed_transport_proof_is_fail_closed(field):
 from agv_mobile_api import manual_transport_ready
 r,s=manual_rig()
 if field=='robot':s['robot_safety']=['TEST_ONLY_CORRUPT']
 elif field=='status':s['robot_safety']['status']=['TEST_ONLY_CORRUPT']
 else:
  key={'approval':'manual_approval','uart':'uart','boundary':'command_boundary','transaction':'stop_transaction'}[field]
  s['robot_safety']['status'][key]=['TEST_ONLY_CORRUPT']
 assert manual_transport_ready(s,stationary=True) is False
