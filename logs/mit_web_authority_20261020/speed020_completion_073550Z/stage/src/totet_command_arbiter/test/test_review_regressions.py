import json
import time
from types import SimpleNamespace
import pytest
from totet_command_arbiter.core import LeaseMux
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.protocol import sign_control, decode_input


def test_queued_selection_cannot_cross_stop_generation():
    n=object.__new__(CommandArbiter)
    n.key=b'T'*32;n.mux=LeaseMux(time.monotonic);n.graph=lambda:[];n.zero=lambda:None
    n.authority_context=None;n.invalid_messages=0;n.generation='a'*32
    raw=sign_control(dict(version=1,action='select',source='WEB',lease_id='b'*32,
                         sequence=1,issued_at=time.time(),armed=False,context={},generation=n.generation),n.key)
    n.stop(SimpleNamespace(data=True))
    assert n.generation!='a'*32
    n.control(SimpleNamespace(data=raw))
    assert n.mux.phase=='STOPPED'


def test_idle_arm_is_zero_until_first_frame_but_active_deadman_still_revokes():
    clock=[10.];m=LeaseMux(lambda:clock[0]);m.select('WEB','a'*32,1)
    m.tick(healthy=True,stationary=True,stop_ack_at=10.);m.renew('WEB','a'*32,2,armed=True)
    for seq in range(3,10):
        clock[0]+=.1;m.renew('WEB','a'*32,seq,armed=True)
        assert m.tick(healthy=True)==(0.,0.)
        assert m.phase=='SELECTED'
    assert m.ingest('WEB','a'*32,1,clock[0],.1,0.)
    assert m.tick(healthy=True)==(.1,0.)
    clock[0]+=.26;m.renew('WEB','a'*32,10,armed=True)
    assert m.tick(healthy=True)==(0.,0.) and m.phase=='STOPPED'


def test_large_integer_in_bounded_json_is_rejected_without_crash():
    raw=json.dumps(dict(version=1,source='WEB',lease_id='a'*32,sequence=1,
                        issued_at=2**9999,linear=0.,angular=0.))
    assert len(raw)<4096
    assert decode_input(raw,time.time()) is None


@pytest.mark.parametrize('field',['commissioning','stop_transaction','command_boundary'])
def test_malformed_guard_nested_field_is_fail_closed(field):
    n=object.__new__(CommandArbiter);n.key=b'T'*32;n.guard_at=time.monotonic()
    n.authority_context={};n.graph=lambda:[];n.guard={field:True}
    assert n.health()==(False,False,None)
