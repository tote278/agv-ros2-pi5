"""Independent offline regressions. No ROS, serial, hardware or encoder imports."""
import ast
import json
import sys
import threading
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src/totet_command_arbiter'))
sys.path.insert(0, str(ROOT/'mobile_app/backend'))
from totet_command_arbiter.core import LeaseMux
from totet_command_arbiter.protocol import decode_control, sign_control
from command_mux_client import MuxAuthority


def offline_node_methods():
    """Compile the actual methods without importing ROS or starting a node."""
    tree = ast.parse((ROOT/'src/totet_command_arbiter/totet_command_arbiter/node.py').read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'CommandArbiter')
    cls.body = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ('control', 'stop', 'revoke')]
    namespace = {'Node': object, 'uuid': uuid, 'decode_control': decode_control, 'time': SimpleNamespace(time=lambda:100.02)}
    exec(compile(ast.Module(body=[cls], type_ignores=[]), '<actual node methods>', 'exec'), namespace)
    return namespace['CommandArbiter']


class ReplayProbe(unittest.TestCase):
    def test_priority_stop_rejects_pre_stop_in_flight_select(self):
        clock = [10.0]
        node = offline_node_methods()()
        node.key = b'R'*32
        node.generation = 'd'*32
        node.mux = LeaseMux(lambda:clock[0])
        node.graph = lambda:[]
        node.zero = lambda:None
        node.authority_context = None
        node.invalid_messages = 0
        payload = dict(version=1, action='select', source='WEB', lease_id='c'*32,
                       sequence=1, issued_at=100.0, armed=False, context={}, generation=node.generation)
        queued = sign_control(payload,node.key)
        node.stop(SimpleNamespace(data=True))
        clock[0] = 10.02
        node.control(SimpleNamespace(data=queued))
        self.assertEqual(node.mux.phase,'STOPPED', 'Pre-STOP signed select reopened SWITCHING')

    def test_unconfirmed_web_request_does_not_rebind_after_generation_stop(self):
        frames=[]
        authority=MuxAuthority(None,frames.append,lambda raw:None,lambda:None,
                               clock=lambda:10.,wall=lambda:100.)
        authority.key=b'R'*32
        state=dict(version=1,phase='IDLE',lease_id=None,pending_lease_id=None,
                   issued_at=100.,generation='d'*32,key_available=True)
        self.assertTrue(authority.observe(json.dumps(state)))
        self.assertTrue(authority.select('WEB')[0])
        # STOP/restart rotates generation before first SELECT status confirmation.
        state.update(phase='STOPPED',generation='e'*32)
        self.assertTrue(authority.observe(json.dumps(state)))
        authority.heartbeat(False,{})
        self.assertFalse(frames, 'Pending pre-STOP source intent was re-signed with new generation')

    def test_idle_arm_fix_keeps_deadman_and_health_revocation(self):
        for fault in ('first_frame_deadman','health','lease'):
            with self.subTest(fault=fault):
                mono=[10.]
                mux=LeaseMux(lambda:mono[0])
                mux.select('WEB','a'*32,1)
                mux.tick(healthy=True,stationary=True,stop_ack_at=10.)
                mux.renew('WEB','a'*32,2,armed=True)
                mono[0]=10.2
                mux.renew('WEB','a'*32,3,armed=True)
                self.assertEqual(mux.tick(healthy=True),(0.,0.))
                if fault=='first_frame_deadman':
                    self.assertTrue(mux.ingest('WEB','a'*32,1,10.2,.1,0.))
                    self.assertEqual(mux.tick(healthy=True),(.1,0.))
                    mono[0]=10.46
                    mux.renew('WEB','a'*32,4,armed=True)
                elif fault=='lease':
                    mono[0]=10.51
                self.assertEqual(mux.tick(healthy=fault!='health'),(0.,0.))
                self.assertEqual(mux.phase,'STOPPED')
                self.assertFalse(mux.renew('WEB','a'*32,5,armed=True))

    def test_web_idle_arm_heartbeat_preserves_lease_until_first_operator_input(self):
        mono = [10.0]
        mux = LeaseMux(lambda:mono[0])
        authority = MuxAuthority.__new__(MuxAuthority)
        authority.lock=threading.RLock()
        authority.confirmed=True;authority.selection_at=mono[0]
        authority.key=b'R'*32;authority.source='WEB';authority.lease='a'*32;authority.generation='d'*32;authority.sequence=2
        authority.clock=lambda:mono[0];authority.wall=lambda:100.+mono[0]-10.
        from totet_command_arbiter.client import LeaseInput
        emitted=[]
        authority.input=LeaseInput('WEB',emitted.append,authority.clock,authority.wall)
        authority.stop_emit=lambda:mux.stop('Authority STOP')
        def control(raw):
            d=decode_control(raw,authority.key,authority.wall())
            self.assertIsNotNone(d)
            mux.renew(d['source'],d['lease_id'],d['sequence'],armed=d['armed'])
        authority.control_emit=control
        mux.select('WEB','a'*32,1)
        mux.tick(healthy=True,stationary=True,stop_ack_at=mono[0])
        mux.renew('WEB','a'*32,2,armed=True)
        for delta in (.0,.1,.2,.26):
            mono[0]=10.+delta
            status=mux.snapshot();status.update(issued_at=authority.wall(),healthy=True,armed_at_unix=100.,generation='d'*32)
            authority.observe(json.dumps(status))
            authority.heartbeat(True,{})
            mux.tick(healthy=True)
        self.assertEqual(mux.phase,'SELECTED', 'Normal idle ARM expired despite fresh Web authority heartbeat')


if __name__ == '__main__':
    unittest.main(verbosity=2)
