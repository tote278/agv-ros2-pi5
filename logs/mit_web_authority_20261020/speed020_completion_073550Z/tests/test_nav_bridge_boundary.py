"""Fake transport only. No ROS init, serial owner, ARM or hardware evidence."""
import sys,time
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
ROOT=Path('/home/nhomtote/robot_ws/logs/mit_web_authority_20261020/speed020_completion_073550Z/stage');sys.path[:0]=[str(ROOT/'src/pi_esp32_bridge')]
from pi_esp32_bridge import cmd_vel_usb as bridge
from pi_esp32_bridge import commissioning_authorization as a
from test_nav_scope import payload

def test_navigation_expiry_and_reconnect_revoke():
 clock=[100.];wall=[time.time()];g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32,clock=lambda:clock[0],wall=lambda:wall[0])
 p=payload(g);p['issued_at_unix']=wall[0];p['expires_at_unix']=wall[0]+1
 token=a.sign_payload(p,b'X'*32);assert g.accept(token,scope=a.NAV_SCOPE,stationary=True,independent_stop_ready=True)
 clock[0]+=2;wall[0]+=2;assert not g.manual_permission('NAV2')
 g.revoke('UART_RECONNECT',invalidate_connection=True)
 assert not g.accept(token,scope=a.NAV_SCOPE,stationary=True,independent_stop_ready=True)

@pytest.mark.parametrize('map_match,write_ok,expected',[(True,True,True),(False,True,False),(True,False,False)])
def test_bridge_navigation_map_and_stop_write(monkeypatch,map_match,write_ok,expected):
 g=a.AuthorizationGate('BOOT','a'*64,key=b'X'*32);token=a.sign_payload(payload(g),b'X'*32);writes=[]
 monkeypatch.setattr(bridge,'optional',lambda _:True);monkeypatch.setattr(bridge,'read_private_file',lambda *args:b'X'*32)
 monkeypatch.setattr(bridge,'read_token',lambda _:token);monkeypatch.setattr(bridge,'selected_navigation_map_sha',lambda:'d'*64 if map_match else 'f'*64)
 now=time.monotonic();n=NS(require_command_arbiter=True,command_owner_valid=lambda:True,refresh_commissioning=lambda:None,
  _last_stop_sent_mono=now-.02,_last_stop_ack_mono=now-.01,commissioning_stationary_verified=lambda:True,
  manual_stop_transport_ready=lambda:True,_commissioning_key_path='MOCK',_motion_certificate_path='MOCK',commissioning_gate=g,
  send_command=lambda v,w:(writes.append((v,w)) or write_ok),latest_command=(0.,0.))
 r=bridge.CmdVelUSB.manual_authorize_motion(n,None,NS())
 assert r.success is expected;assert all(v==(0.,0.) for v in writes)
 if not write_ok:assert not g.manual_permission('NAV2')
