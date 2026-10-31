import sys,time,threading
from pathlib import Path
import pytest
sys.path[:0]=[str(Path.cwd()/'mobile_app/backend'),str(Path.cwd()/'tools'),str(Path.cwd()/'src/pi_esp32_bridge')]
import agv_mobile_api as api
from fastapi.testclient import TestClient
@pytest.fixture
def rig(monkeypatch):
 monkeypatch.setattr(api.ControlAuth,'_stored_pin',lambda self:None)
 app=api.create_app(mock=True,start_runtime=False);r=app.state.runtime
 r.auth.valid=lambda t:t=='TEST_ONLY';r.auth.session_status=lambda t:{'valid':t=='TEST_ONLY'}
 r.realtime=lambda **kw:{'status':{}}
 lost=[];original=r.connection_lost
 def loss(i):lost.append(i);return original(i)
 r.connection_lost=loss
 return TestClient(app),r,lost

def pong(ws):
 ws.send_json({'type':'ping'})
 for i in range(20):
  m=ws.receive_json()
  if m.get('type')=='pong':return
 raise AssertionError('no pong')

def test_repeat_authentication_does_not_disconnect_same_connection(rig):
 c,r,lost=rig
 with c.websocket_connect('/ws/realtime') as w:
  w.send_json({'type':'authenticate','token':'TEST_ONLY'});pong(w)
  ident=next(iter(r.control_connections));lost.clear()
  w.send_json({'type':'authenticate','token':'TEST_ONLY'});pong(w)
  assert ident in r.control_connections
  assert lost==[],'BUG: repeated same-token authenticate revoked its own connection'

def test_monitor_disconnect_cannot_remove_authenticated_connection(rig):
 c,r,lost=rig
 with c.websocket_connect('/ws/realtime?token=TEST_ONLY') as owner:
  pong(owner);ident=next(iter(r.control_connections))
  with c.websocket_connect('/ws/realtime') as monitor:pong(monitor)
  assert ident in r.control_connections

def test_second_socket_same_session_does_not_replace_first(rig):
 c,r,lost=rig
 with c.websocket_connect('/ws/realtime?token=TEST_ONLY') as first:
  pong(first);ident=next(iter(r.control_connections));lost.clear()
  from starlette.websockets import WebSocketDisconnect
  with pytest.raises(WebSocketDisconnect) as exc:
   with c.websocket_connect('/ws/realtime?token=TEST_ONLY') as other:other.receive_json()
  assert exc.value.code==4409
  assert list(r.control_connections)==[ident]
  assert ident not in lost
