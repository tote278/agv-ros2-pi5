"""Offline dependency regression, no ROS, PIN, command requests or motor calls."""
import time
from types import SimpleNamespace as NS
from agv_mobile_api import create_app
from web_ultrasonic import explain_blockers


def test_disarmed_mux_binding_uses_robot_transport_status_when_sonar_is_absent():
 r=create_app(mock=False,start_runtime=False).state.runtime;b=r.bridge;seen=[]
 b.robot_safety={'ultrasonic_role':'OPTIONAL_TELEMETRY','motion_permitted':False,
  'context':{k:'SYNTHETIC_'+k for k in ('host_boot_id','source_sha256','epoch_nonce','connection_epoch_nonce')}}
 b.robot_safety_seen=time.monotonic();b.source_lease_alive=lambda:True
 b.command_mux=NS(source='WEB',heartbeat=lambda armed,context:seen.append((armed,context)))
 b._command_mux_tick()
 assert seen==[(False,b.robot_safety['context'])]


def test_optional_sonar_diagnostics_do_not_request_commissioning():
 g={'ultrasonic_role':'OPTIONAL_TELEMETRY','commissioning':{'required':False}}
 s=explain_blockers(g,True)
 assert s['commissioning_state']=='NOT_REQUIRED'
 assert not set(s['codes'])&{'COMMISSIONING_PENDING','OPERATOR_KEY_UNAVAILABLE','MOTION_APPROVAL_PENDING'}
 assert 'SENSOR_UNAVAILABLE' in s['codes'] and s['grants_motion'] is False


def test_optional_profile_arm_reason_is_independent_stop_not_sonar_commissioning():
 r=create_app(mock=False,start_runtime=False).state.runtime
 s=r.bridge.snapshot();s['robot_safety']={'fresh':True,'status':{'ultrasonic_role':'OPTIONAL_TELEMETRY','motion_permitted':False}}
 gate=r.arm_gate(s)
 assert not gate['ready']
 assert 'INDEPENDENT_STOP' in [c['code'] for c in gate['checks']]
 assert 'COMMISSIONING' not in [c['code'] for c in gate['checks']]
