"""Run actual keyboard main with fake clocks/TTY/API/ROS; never publish to a graph."""
from types import SimpleNamespace as NS
import pytest
import safe_keyboard_teleop as t

@pytest.mark.parametrize('fault',[False,True])
def test_input_pause_keeps_ui_and_arm_is_single_transition(monkeypatch,capsys,fault):
    clock=[10.];ticks=[0];current=[b''];calls=[];sent=[];nodes=[]
    state={'phase':'SELECTED','active_source':'KEYBOARD','lease_id':'TEST_ONLY',
        'generation':'TEST_ONLY','armed':False,'healthy':True,'motion_authorized':True,
        'command_profile':'MAPPING_020_V2','control_mode':'MANUAL_OPEN_LOOP','odometry_trusted':False,
        'command_limits':{'linear_m_s':.2,'reverse_m_s':.03,'angular_rad_s':.15},'last_output':[0.,0.]}
    limits=state['command_limits'];clients=[]
    class Client:
        def __init__(self):
            self.last={'grant_phase':'READY_ARM'};self.confirm_at=None;self.pause_at=None;clients.append(self)
        def open(self):return self.last
        def tick(self):
            if fault and ticks[0]>=8:self.last={'grant_phase':'FAILED','reason_code':'AUTH_REVOKED','grant_error':'TEST_ONLY_UART_FAULT'}
            return self.last
        def request(self,action):
            calls.append((ticks[0],action))
            if action=='arm':
                self.confirm_at=ticks[0]+3;self.last={'grant_phase':'READY_ARM','armed':True}
            elif action=='pause':
                self.confirm_at=None;self.pause_at=ticks[0]+3 # stale pre-STOP DDS status for150ms
                self.last={'grant_phase':'PAUSED','armed':False}
            elif action=='prepare':
                state.update(phase='SELECTED',active_source='KEYBOARD',healthy=True)
                self.last={'grant_phase':'READY_ARM','armed':False}
            return self.last
        def close(self):calls.append((ticks[0],'close'))
    class Node:
        def __init__(self,*args):
            self.require_bridge=True;nodes.append(self)
            self.lease_input=NS(state=state,selected=lambda:state['phase']=='SELECTED',bounds=lambda:limits)
        def health_issue(self):return None
        def stop(self):calls.append((ticks[0],'priority_stop'))
        def send(self,v,w):sent.append((ticks[0],clock[0],v,w))
        def destroy_node(self):pass
    def spin(node,timeout_sec=0):
        clock[0]+=timeout_sec
        if clients and clients[0].pause_at is not None and ticks[0]>=clients[0].pause_at:
            state.update(armed=False,phase='STOPPED',active_source=None,healthy=False);clients[0].pause_at=None
        if clients and clients[0].confirm_at is not None and ticks[0]>=clients[0].confirm_at:
            state['armed']=True;clients[0].confirm_at=None
    def select(*args):
        ticks[0]+=1;clock[0]+=.05
        schedule={**{i:b'i' for i in (1,2,3,4,5,6,20,21,22,23,24,25)},30:b'k',35:b'\x03'}
        current[0]=schedule.get(ticks[0],b'')
        assert ticks[0]<50,'UI failed to reach controlled Ctrl+C exit'
        return ([0] if current[0] else [],[],[])
    monkeypatch.setattr(t,'Keyboard',Node);monkeypatch.setattr(t,'LocalKeyboardClient',Client)
    monkeypatch.setattr(t.time,'monotonic',lambda:clock[0])
    monkeypatch.setattr(t.rclpy,'init',lambda **_:None);monkeypatch.setattr(t.rclpy,'ok',lambda:True)
    monkeypatch.setattr(t.rclpy,'spin_once',spin);monkeypatch.setattr(t.rclpy,'shutdown',lambda:None)
    monkeypatch.setattr(t.select,'select',select);monkeypatch.setattr(t.os,'read',lambda *_:current[0])
    monkeypatch.setattr(t.sys,'stdin',NS(isatty=lambda:True,fileno=lambda:0))
    monkeypatch.setattr(t.sys,'argv',['TEST_ONLY','--linear','.20','--angular','.15'])
    monkeypatch.setattr(t.termios,'tcgetattr',lambda *_:[]);monkeypatch.setattr(t.termios,'tcsetattr',lambda *_:None)
    monkeypatch.setattr(t.termios,'tcflush',lambda *_:None);monkeypatch.setattr(t.tty,'setcbreak',lambda *_:None)
    t.main()
    out=capsys.readouterr().out
    arms=[tick for tick,action in calls if action=='arm']
    if fault:
        assert arms==[1] and 'AUTH_REVOKED' in out
    else:
        assert ticks[0]==35 # did not exit on deadman or k/Space
        assert arms==[1], (calls,out) # ordinary input expiry retains healthy authority
        assert 'input_gap=' in out and 'STOPPED / WAIT_INPUT' in out
        assert len([x for x in calls if x[1]=='pause'])==1 # explicit k only
        assert all(v==w==0 for tick,_,v,w in sent if 13<=tick<20)
    assert len([x for x in calls if x[1]=='close'])==1 # exit only, not normal pause


def test_buffered_tty_style_reads_hide_queued_repeats_from_select_but_os_read_does_not():
    import io,os,select
    read_fd,write_fd=os.pipe()
    reader=io.TextIOWrapper(io.BufferedReader(io.FileIO(read_fd,'rb',closefd=True)))
    try:
        os.write(write_fd,b'iii') # SYNTHETIC bytes only; not a real terminal/robot.
        assert reader.read(1)=='i'
        assert select.select([read_fd],[],[],0)[0]==[] # remaining bytes prefetched
        assert reader.read(1)=='i'
    finally:reader.close();os.close(write_fd)
    read_fd,write_fd=os.pipe()
    try:
        os.write(write_fd,b'iii')
        for _ in range(3):
            assert select.select([read_fd],[],[],0)[0]==[read_fd]
            assert os.read(read_fd,1)==b'i'
    finally:os.close(read_fd);os.close(write_fd)
