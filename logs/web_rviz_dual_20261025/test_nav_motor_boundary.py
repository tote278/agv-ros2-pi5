"""Actual Bridge NAV2 signed-scope/motion-start methods, fake R1 transport only."""
import sys,time,importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,str(Path.cwd()/'src/pi_esp32_bridge/test'))
from test_manual_bridge_policy import manual_bridge
from pi_esp32_bridge import cmd_vel_usb as bm
from pi_esp32_bridge import commissioning_authorization as a
from pi_esp32_bridge.protocol import decode_frame,encode_frame
spec=importlib.util.spec_from_file_location('nav_boundary_payload',Path.cwd()/'logs/mit_web_authority_20261020/nav2_completion/tests/test_nav_scope.py');data=importlib.util.module_from_spec(spec);spec.loader.exec_module(data)

def test_nav_idle_continuation_cannot_turn_historical_ack_into_new_motor_start(monkeypatch):
 n,_=manual_bridge();g=a.AuthorizationGate('TEST_ONLY_BOOT','a'*64,key=b'X'*32)
 assert g.accept(a.sign_payload(data.payload(g),b'X'*32),scope=a.NAV_SCOPE,stationary=True,independent_stop_ready=True)
 n.commissioning_gate=g;monkeypatch.setattr(bm,'selected_navigation_map_sha',lambda:'d'*64)
 # Old matched STOP is not a new motion-start ACK.
 n._last_stop_sent_mono=time.monotonic()-20;n._last_stop_ack_mono=time.monotonic()-19
 n.send_command(.1,0.);assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
 first_seq=decode_frame(n.ser.writes[-1]).sequence;written=len(n.ser.writes)
 n.send_command(.1,0.);assert len(n.ser.writes)==written # no cached nonzero before newACK
 n.handle_serial_line(encode_frame('ACK',first_seq,('OK',)).decode().strip());time.sleep(.02)
 n._commissioning_stationary.update(at=time.monotonic(),safety_stop=False,pwm_left=0,pwm_right=0,command_age_ms=20)
 n.send_command(.1,0.);assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.1000','0.0000')
 n.send_command(0.,0.);n._commissioning_stationary.update(at=time.monotonic(),safety_stop=True,pwm_left=0,pwm_right=0)
 n.send_command(.1,0.);assert decode_frame(n.ser.writes[-1]).fields[:2]==('0.0000','0.0000')
 second_seq=decode_frame(n.ser.writes[-1]).sequence;assert second_seq!=first_seq
 n.handle_serial_line(encode_frame('ACK',first_seq,('OK',)).decode().strip());written=len(n.ser.writes)
 n.send_command(.1,0.);assert len(n.ser.writes)==written # oldACK cannot release secondGoal
