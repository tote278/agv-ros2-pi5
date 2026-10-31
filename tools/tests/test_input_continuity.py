"""SYNTHETIC input/HTTP/PTY only; no live ROS, authority, ARM or motor IO."""
from types import SimpleNamespace as NS
import os
import pty
import select
import termios
import tty
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import pytest
import safe_keyboard_teleop as t
from command_mux_client import LocalKeyboardClient


@pytest.mark.parametrize('gap,fault',[(g,False) for g in [.277,.2964,.275,.2808,.2812,.2524,.2684]]+[(.277,True)])
def test_real_log_gaps_zero_without_regrant_and_direction_keys_stay_live(monkeypatch,capsys,gap,fault):
    clock=[10.];events=[];raw=[b''];calls=[];sent=[];clients=[]
    state={'phase':'SELECTED','active_source':'KEYBOARD','lease_id':'TEST_ONLY',
        'generation':'TEST_ONLY','armed':False,'healthy':True,'motion_authorized':True,
        'command_profile':'MAPPING_020_V2','control_mode':'MANUAL_OPEN_LOOP',
        'odometry_trusted':False,'command_limits':{'linear_m_s':.2,'reverse_m_s':.03,'angular_rad_s':.15},'last_output':[0.,0.]}
    first=10.12
    # First intent arms, a NEW key is required before any command. After each
    # observed slow repeat/change interval the command must expire, not authority.
    schedule=[(10.06,b'i'),(first,b'i'),(first+gap,b'j'),(first+2*gap,b'l'),
              (first+3*gap,b','),(first+4*gap,b'i'),(first+4*gap+.08,b'k'),
              (first+4*gap+.18,b'\x03')]
    class Client:
        def __init__(self):self.last={'grant_phase':'READY_ARM','armed':False};clients.append(self)
        def open(self):return self.last
        def tick(self):
            if fault and clock[0]>=first+gap+.06:
                self.last={'grant_phase':'FAILED','reason_code':'AUTH_REVOKED','grant_error':'TEST_ONLY_UART_FAULT'}
            return self.last
        def request(self,action):
            calls.append((clock[0],action))
            if action=='arm':state['armed']=True;self.last.update(armed=True)
            if action=='pause':state.update(armed=False,phase='STOPPED',active_source=None);self.last.update(grant_phase='PAUSED',armed=False)
            return self.last
        def close(self):calls.append((clock[0],'close'))
    class Node:
        def __init__(self,*_):self.require_bridge=True;self.lease_input=NS(state=state,selected=lambda:state['phase']=='SELECTED',bounds=lambda:state['command_limits'])
        def health_issue(self):return None
        def stop(self):calls.append((clock[0],'priority_stop'))
        def send(self,v,w):sent.append((clock[0],v,w))
        def destroy_node(self):pass
    def wait(read,write,error,timeout):
        end=clock[0]+max(timeout,1e-6)
        if schedule and schedule[0][0]<=end:
            clock[0],raw[0]=schedule.pop(0);events.append((clock[0],raw[0]));return ([0],[],[])
        clock[0]=end
        assert clock[0]<14,'ordinary timeout closed or stalled input processing'
        return ([],[],[])
    monkeypatch.setattr(t,'Keyboard',Node);monkeypatch.setattr(t,'LocalKeyboardClient',Client)
    monkeypatch.setattr(t.time,'monotonic',lambda:clock[0]);monkeypatch.setattr(t.select,'select',wait)
    monkeypatch.setattr(t.os,'read',lambda *_:raw[0]);monkeypatch.setattr(t.rclpy,'init',lambda **_:None)
    monkeypatch.setattr(t.rclpy,'ok',lambda:True);monkeypatch.setattr(t.rclpy,'shutdown',lambda:None)
    monkeypatch.setattr(t.rclpy,'spin_once',lambda _,timeout_sec=0:clock.__setitem__(0,clock[0]+timeout_sec))
    monkeypatch.setattr(t.sys,'stdin',NS(isatty=lambda:True,fileno=lambda:0))
    monkeypatch.setattr(t.sys,'argv',['TEST_ONLY','--linear','.20','--angular','.15'])
    monkeypatch.setattr(t.termios,'tcgetattr',lambda *_:[]);monkeypatch.setattr(t.termios,'tcsetattr',lambda *_:None)
    monkeypatch.setattr(t.termios,'tcflush',lambda *_:None);monkeypatch.setattr(t.tty,'setcbreak',lambda *_:None)
    t.main();output=capsys.readouterr().out
    if fault:
        assert len(events)<8 and 'AUTH_REVOKED' in output
        assert [a for _,a in calls].count('arm')==1
        assert [a for _,a in calls].count('close')==1
        assert calls[-2][1]=='close' and calls[-1][1]=='priority_stop'
        assert all(v==w==0 for stamp,v,w in sent if stamp>=first+gap+.12)
        return
    assert len(events)==8,'UI must remain open through normal deadman and STOP until Ctrl+C'
    assert [a for _,a in calls].count('arm')==1,(calls,output)
    assert [a for _,a in calls].count('pause')==1,'only explicit k uses priority STOP/pause'
    assert [a for _,a in calls].count('close')==1
    for value in [(0.,.15),(0.,-.15),(-.03,0.),(.2,0.)]:
        assert any((v,w)==value for _,v,w in sent),(value,sent)
    # Every slow interval must contain ZERO at the original250ms deadline.
    for i in range(4):
        deadline=first+i*gap+.25
        zeros=[stamp for stamp,v,w in sent if v==w==0 and deadline-1e-6<=stamp<first+(i+1)*gap]
        assert zeros and min(zeros)-deadline<=.002,(deadline,zeros,sent)
    assert all(v==w==0 for stamp,v,w in sent if stamp>=first+4*gap+.08)
    assert 'WAIT_INPUT' in output and 'TELEOP STOP:' not in output


def test_pty_reads_each_direction_and_stop_without_text_buffer_prefetch():
    master,slave=pty.openpty();old=termios.tcgetattr(slave)
    try:
        tty.setcbreak(slave);os.write(master,b'ijl,k ')
        received=[]
        for _ in range(6):
            assert select.select([slave],[],[],.1)[0]
            received.append(os.read(slave,1))
        assert b''.join(received)==b'ijl,k '
        assert not select.select([slave],[],[],.01)[0]
    finally:termios.tcsetattr(slave,termios.TCSANOW,old);os.close(slave);os.close(master)


def test_old_pty_backlog_after_reader_stall_is_discarded_not_replayed():
    master,slave=pty.openpty();old=termios.tcgetattr(slave)
    try:
        tty.setcbreak(slave);os.write(master,b'iii')
        assert select.select([slave],[],[],.1)[0]
        assert t.discard_stalled_input(slave,.2964)
        assert not select.select([slave],[],[],.01)[0]
        os.write(master,b'j') # a NEW event after the discarded stall
        assert select.select([slave],[],[],.1)[0]
        assert not t.discard_stalled_input(slave,.05)
        assert os.read(slave,1)==b'j'
    finally:termios.tcsetattr(slave,termios.TCSANOW,old);os.close(slave);os.close(master)


def test_slow_http_ping_does_not_block_input_or_repeat_forever(monkeypatch):
    c=LocalKeyboardClient.__new__(LocalKeyboardClient)
    c.last={'grant_phase':'READY_ARM','armed':True};c.closed=False;c.next_ping=0.
    c._ping_future=None;c._ping_started=0.;c._executor=ThreadPoolExecutor(max_workers=1)
    entered=threading.Event();release=threading.Event();calls=[]
    def exchange(action):
        calls.append(action);entered.set();assert release.wait(1)
        return {'grant_phase':'READY_ARM','armed':True}
    monkeypatch.setattr(c,'_exchange',exchange,raising=False)
    # Old synchronous tick -> request would block; use the same synthetic delay.
    monkeypatch.setattr(c,'request',exchange)
    try:
        start=time.monotonic();c.tick();elapsed=time.monotonic()-start
        assert elapsed<.05,'HTTP heartbeat must not block250ms input deadline'
        assert entered.wait(.2)
        for _ in range(5):c.tick()
        assert calls==['ping'],'one in-flight request; no autonomous background renew loop'
        release.set();c._ping_future.result(timeout=.5);c.tick()
        assert c.last['armed'] is True
    finally:release.set();c._executor.shutdown(wait=True)
