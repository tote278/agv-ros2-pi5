import math
import pytest
from totet_command_arbiter.core import LeaseMux


class Clock:
    now=10.
    def __call__(self):return self.now


@pytest.fixture
def clock():return Clock()


@pytest.fixture
def mux(clock):return LeaseMux(clock)


def activate(mux, clock, source='WEB', lease='a'*32):
    assert mux.select(source,lease,1)
    assert mux.tick(healthy=True,stationary=True,stop_ack_at=clock.now-.01)==(0.,0.)
    clock.now+=.01
    assert mux.tick(healthy=True,stationary=True,stop_ack_at=clock.now)==(0.,0.)
    assert mux.renew(source,lease,2,armed=True)
    return lease


def test_default_never_moves(mux):
    assert not mux.ingest('WEB','a'*32,1,10.,.1,.3)
    assert mux.tick(healthy=True,stationary=True,stop_ack_at=10.)==(0.,0.)


def test_switch_requires_new_stop_ack_and_fresh_command(mux,clock):
    lease=activate(mux,clock)
    assert mux.ingest('WEB',lease,1,clock.now,.1,.3)
    assert mux.tick(healthy=True)==(.1,.3)
    assert mux.select('KEYBOARD','b'*32,1)
    assert mux.tick(healthy=True,stationary=True,stop_ack_at=clock.now-.001)==(0.,0.)
    assert not mux.ingest('KEYBOARD','b'*32,1,clock.now,.1,0)
    clock.now+=.01
    assert mux.tick(healthy=True,stationary=True,stop_ack_at=clock.now)==(0.,0.)
    assert mux.renew('KEYBOARD','b'*32,2,armed=True)
    assert not mux.ingest('WEB',lease,2,clock.now,.1,0)
    assert mux.tick(healthy=True)==(0.,0.)


@pytest.mark.parametrize('missing', ['ARM','health','lease','command'])
def test_each_permission_or_deadline_loss_stops(mux,clock,missing):
    lease=activate(mux,clock)
    assert mux.ingest('WEB',lease,1,clock.now,.1,0)
    if missing=='ARM':assert mux.renew('WEB',lease,3,armed=False)
    if missing=='lease':clock.now+=.31
    if missing=='command':
        clock.now+=.26
        assert mux.renew('WEB',lease,3,armed=True)
    assert mux.tick(healthy=missing!='health')==(0.,0.)
    assert not mux.ingest('WEB',lease,2,clock.now,.1,0)


def test_stop_cannot_be_undone_by_renew_or_replay(mux,clock):
    lease=activate(mux,clock)
    mux.stop('operator')
    assert not mux.renew('WEB',lease,3,armed=True)
    assert not mux.select('WEB',lease,4)
    assert mux.tick(healthy=True)==(0.,0.)


@pytest.mark.parametrize('value',[math.nan, math.inf, -.081, .201])
def test_bad_velocity_rejected_instead_of_clamped(mux,clock,value):
    lease=activate(mux,clock)
    assert not mux.ingest('WEB',lease,1,clock.now,value,0)
    assert mux.tick(healthy=True)==(0.,0.)


def test_duplicate_stale_or_previous_arm_data_not_replayed(mux,clock):
    lease=activate(mux,clock)
    assert not mux.ingest('WEB',lease,1,clock.now-.3,.1,0)
    assert mux.ingest('WEB',lease,2,clock.now,-.08,-.3)
    assert not mux.ingest('WEB',lease,2,clock.now,.1,.3)
    assert mux.tick(healthy=True)==(0.,0.)


def test_clock_backwards_revokes_and_switch_timeout_stays_stopped(mux,clock):
    assert mux.select('WEB','a'*32,1)
    clock.now+=1.01
    assert mux.tick(healthy=True)==(0.,0.)
    assert not mux.renew('WEB','a'*32,2,armed=True)
    clock.now=9.
    assert mux.tick(healthy=True)==(0.,0.)
