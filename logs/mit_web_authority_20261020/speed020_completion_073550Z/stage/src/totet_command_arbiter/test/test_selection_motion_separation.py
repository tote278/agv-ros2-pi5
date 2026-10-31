"""Pure regression: source lease is disarmed; motion approval remains immutable when armed."""
import time
from unittest.mock import patch
from types import SimpleNamespace
import pytest
from totet_command_arbiter.core import LeaseMux
from totet_command_arbiter.node import CommandArbiter
from totet_command_arbiter.protocol import sign_control

CTX={'host_boot_id':'SYNTHETIC_TEST_ONLY','source_sha256':'c'*64,'connection_epoch_nonce':'b'*32,'epoch_nonce':'a'*32}

def rig():
    clock=[10.];n=object.__new__(CommandArbiter);n.key=b'T'*32;n.generation='d'*32;n.mux=LeaseMux(lambda:clock[0])
    n.authority_context=None;n.invalid_messages=0;n.graph=lambda:[];n.arm_wall=0.;sent=[];n.zero=lambda:sent.append((0.,0.))
    def control(action,sequence,context=CTX,armed=False,lease='e'*32):
        payload=dict(version=1,action=action,sequence=sequence,context=context,armed=armed,source='WEB',
                     lease_id=lease,generation=n.generation,issued_at=time.time())
        n.control(SimpleNamespace(data=sign_control(payload,n.key)))
    control('select',1)
    return n,clock,sent,control


def test_disarmed_selection_survives_approval_epoch_changes_but_never_grants_motion():
    n,clock,sent,control=rig()
    for sequence in range(2,15):
        clock[0]+=.1;context={**CTX,'epoch_nonce':f'{sequence:032x}'}
        control('renew',sequence,context)
        assert n.mux.tick(healthy=False,stationary=False,stop_ack_at=10.01)==(0.,0.)
    assert n.mux.phase=='SWITCHING' and n.mux.control_seq==14
    n.mux.tick(healthy=False,stationary=True,stop_ack_at=10.01)
    assert n.mux.phase=='SELECTED' and not n.mux.armed
    assert not n.mux.ingest('WEB','e'*32,1,clock[0],.1,.3)
    assert sent==[(0.,0.)]


@pytest.mark.parametrize('field',['host_boot_id','source_sha256','connection_epoch_nonce'])
def test_transport_changes_revoke_even_disarmed_selection(field):
    n,clock,sent,control=rig();control('renew',2,{**CTX,field:'changed'})
    assert n.mux.phase=='STOPPED' and n.authority_context is None and sent[-1]==(0.,0.)


def test_armed_context_cannot_be_rebound_or_silently_rearmed():
    n,clock,sent,control=rig();n.mux.tick(healthy=True,stationary=True,stop_ack_at=10.)
    control('renew',2,armed=True)
    assert n.mux.armed
    control('renew',3,{**CTX,'epoch_nonce':'f'*32},armed=True)
    assert n.authority_context==CTX and n.mux.control_seq==2
    control('renew',4,{**CTX,'epoch_nonce':'f'*32},armed=False)
    assert n.mux.phase=='STOPPED' and not n.mux.armed


def test_wrong_or_old_lease_cannot_update_disarmed_context():
    n,clock,sent,control=rig()
    control('renew',2,{**CTX,'epoch_nonce':'f'*32},lease='1'*32)
    assert n.authority_context==CTX and n.mux.control_seq==1
