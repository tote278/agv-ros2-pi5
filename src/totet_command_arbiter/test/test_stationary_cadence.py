"""Regression for observed zero-CMD feed suppressing ESP32 STOP watchdog.
Pure methods/fake clock; no ROS initialization, serial or robot commands.
"""
import time
from types import SimpleNamespace
from totet_command_arbiter.core import LeaseMux
from totet_command_arbiter.node import CommandArbiter


def node(clock):
    n=object.__new__(CommandArbiter);n.mux=LeaseMux(lambda:clock[0])
    n.guard={}
    n.guard_at=time.monotonic();n.graph=lambda:[];n.health=lambda:(True,True,clock[0])
    n.key=b'T'*32;n.generation='a'*32;n.arm_wall=0.;n.invalid_messages=0;n.authority_context=None
    n.last_output=None;n.output_time=None;n.output=SimpleNamespace(publish=lambda m:commands.append((m.linear.x,m.angular.z)))
    n.status_pub=SimpleNamespace(publish=lambda m:None)
    commands=[]
    return n,commands


def test_disarmed_idle_does_not_continuously_refresh_mcu_cmd_watchdog():
    clock=[10.];n,commands=node(clock)
    for i in range(25):clock[0]+=.05;n.tick()
    assert commands==[(0.,0.)]
    n.stop(SimpleNamespace(data=True))
    assert commands==[(0.,0.),(0.,0.)]  # Priority STOP always emits immediately.


def test_armed_nonzero_has_normal_cadence_but_stop_zero_is_not_repeated():
    clock=[10.];n,commands=node(clock);m=n.mux
    m.select('WEB','b'*32,1);m.tick(healthy=True,stationary=True,stop_ack_at=10.)
    m.renew('WEB','b'*32,2,armed=True);m.ingest('WEB','b'*32,1,10.,.1,.3)
    n.tick();clock[0]+=.05;n.tick()
    assert commands==[(.1,.3),(.1,.3)]
    n.stop(SimpleNamespace(data=True));n.tick();n.tick()
    assert commands[-1]==(0.,0.) and commands.count((0.,0.))==1


def test_stop_handshake_allows_measured_watchdog_settle_then_fresh_ack():
    clock=[10.];m=LeaseMux(lambda:clock[0]);m.select('WEB','a'*32,1)
    for sequence in range(2,15):
        clock[0]+=.1;m.renew('WEB','a'*32,sequence,armed=False)
        assert m.tick(healthy=False,stationary=False,stop_ack_at=10.)==(0.,0.)
    assert m.phase=='SWITCHING'
    m.tick(healthy=False,stationary=True,stop_ack_at=10.01)
    assert m.phase=='SELECTED' and not m.armed


def test_handshake_remains_bounded_with_no_stationary_evidence():
    clock=[10.];m=LeaseMux(lambda:clock[0]);m.select('WEB','a'*32,1)
    for sequence in range(2,22):
        clock[0]+=.1;m.renew('WEB','a'*32,sequence,armed=False)
        m.tick(healthy=False,stationary=False,stop_ack_at=clock[0])
    clock[0]=12.05;m.tick(healthy=False,stationary=False,stop_ack_at=clock[0])
    assert m.phase=='STOPPED' and not m.armed
