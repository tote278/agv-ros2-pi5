"""Changed admission scopes on real classes, no ROS init or hardware IO."""
import time
from types import SimpleNamespace as NS
import pytest
from totet_command_arbiter.node import CommandArbiter,manual_trial_metadata
from pi_esp32_bridge.commissioning_authorization import AuthorizationGate,sign_payload,WEB_LIMITS
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from pi_esp32_bridge.protocol import decode_frame

def gate():
 g=AuthorizationGate('TEST_BOOT','a'*64,key=b'X'*32)
 p={'version':1,'scope':'WEB_MANUAL_SESSION','provenance':'AUTHENTICATED_PIN_CLIENT','operator':'PIN_SESSION',
 'context':g.context(),'issued_at_unix':time.time(),'expires_at_unix':time.time()+60,
 'web_session_id':'b'*32,'operation_mode':'MAPPING_MANUAL','allowed_sources':['WEB'],
 'control_mode':'MANUAL_OPEN_LOOP','command_profile':'WEB_MAPPING_010_V1','limits':dict(WEB_LIMITS)}
 assert g.accept(sign_payload(p,b'X'*32),scope='WEB_MANUAL_SESSION',stationary=False,independent_stop_ready=True)
 return g

def mux():
 g=gate();n=object.__new__(CommandArbiter);n.key=b'X'*32;n.guard_at=time.monotonic();n.graph=lambda:[]
 n.authority_context={**g.context(),'web_session_id':'b'*32};n.mux=NS(source='WEB',pending=None)
 n.guard={'ultrasonic_role':'OPTIONAL_TELEMETRY','context':g.context(),'motion_permitted':True,
 'manual_approval':g.manual_snapshot(),'core_telemetry_fresh':True,
 'command_boundary':{'require_arbiter':True,'owner_fault':False},
 'uart':{'command_protocol':'R1','stop_confirmation_pending':False},
 'stop_transaction':{'stationary_verified':False,'manual_start_ready':True,'last_stop_ack_mono':time.monotonic()-.01}}
 return n


def test_web_mux_binding_and_no_fake_stationary():
 n=mux();assert n.health()[:2]==(True,True)
 assert n.guard['stop_transaction']['stationary_verified'] is False
 assert manual_trial_metadata(n.guard['manual_approval'])[0]

@pytest.mark.parametrize('fault',['client','source','stale','uart','owner','revoked','limits'])
def test_web_mux_rejects_wrong_binding_or_safety(fault):
 n=mux()
 if fault=='client':n.authority_context['web_session_id']='c'*32
 if fault=='source':n.mux.source='KEYBOARD'
 if fault=='stale':n.guard_at-=1
 if fault=='uart':n.guard['uart']['stop_confirmation_pending']=True
 if fault=='owner':n.guard['command_boundary']['owner_fault']=True
 if fault=='revoked':n.guard['manual_approval']['authorized']=False
 if fault=='limits':n.guard['manual_approval']['limits']['linear_m_s']=.20
 assert not n.health()[0]


def test_bridge_manual_admission_uses_signed_web_not_encoder_override():
 n=object.__new__(CmdVelUSB);n.commissioning_gate=gate();n.manual_stop_transport_ready=lambda:True
 n._open_loop_start_consumed=False
 assert n.manual_start_ready()
 n.manual_stop_transport_ready=lambda:False;assert not n.manual_start_ready()
 n.manual_stop_transport_ready=lambda:True;n.commissioning_gate.revoke('TEST_ONLY')
 assert not n.manual_start_ready()


def test_web_uses_existing_first_command_zero_execution_barrier():
 n=object.__new__(CmdVelUSB);n.commissioning_gate=gate();n.ultrasonic_role='OPTIONAL_TELEMETRY'
 n.refresh_commissioning=lambda:None;n.motor_interlock_clear=lambda:True
 writes=[];n.ser=NS(write=lambda packet:writes.append(packet) or len(packet))
 n.tx_sequence=0;n.mapping_pwm=120;n.latest_command=(0.,0.);n.last_cmd_time=None
 n._manual_in_motion=False;n._stop_confirmation_pending=False;n.watchdog_stop_sent=False
 n.get_logger=lambda:NS(debug=lambda _:None,info=lambda _:None,error=lambda _:None,warning=lambda _:None)
 assert n.send_command(.05,0.)
 assert decode_frame(writes[-1]).fields[:2]==('0.0000','0.0000')
 assert n._motion_zero_barrier is not None
