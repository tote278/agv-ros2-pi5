"""Offline tests; never open a robot port, publish ROS or signal a real PID."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
import signal

import pytest

from pi_esp32_bridge.cmd_vel_uart import CmdVelUART

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('uart_startup_guard',ROOT/'tools/uart_startup_guard.py')
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def healthy():
    h=guard.HealthWindow()
    for i in range(31):
        for key in ('odom','imu'):
            h.sample(key,100+i*.05,True,10+i*.05)
    for key in ('rpm_left','rpm_right','pwm_left','pwm_right'):
        h.values[key]=(0.,11.5)
    h.values['safety']=(True,11.5)
    return h


def owners():
    return {'/odom':['cmd_vel_usb'],'/imu/data_raw':['cmd_vel_usb']}


def test_requires_actual_stamped_samples_and_stop():
    assert healthy().evaluate(11.5,owners())['ready']
    assert not guard.HealthWindow().evaluate(11.5,owners())['ready']


@pytest.mark.parametrize('fault',['odom_missing','imu_missing','stale','stamp','value','rpm','pwm','stop_unknown','stop_false','duplicate','wrong_owner','command'])
def test_health_rejects_failures(fault):
    h=healthy();p=owners();now=11.5
    if fault=='odom_missing':h.samples['odom'].clear()
    if fault=='imu_missing':h.samples['imu'].clear()
    if fault=='stale':now=15.
    if fault=='stamp':h.sample('odom',100,True,now)
    if fault=='value':h.sample('imu',102,False,now)
    if fault=='rpm':h.values['rpm_left']=(1.,now)
    if fault=='pwm':h.values['pwm_left']=(120,now)
    if fault=='stop_unknown':h.values.pop('safety')
    if fault=='stop_false':h.values['safety']=(False,now)
    if fault=='duplicate':p['/odom'].append('cmd_vel_usb')
    if fault=='wrong_owner':p['/imu/data_raw']=['other_node']
    if fault=='command':h.fault='Nonzero command during startup'
    assert not h.evaluate(now,p)['ready']


def run_supervisor(tmp_path,results,fail_free=False):
    events=[];opened=set();next_pid=iter(range(90000,90010));answers=iter(results)
    class Process:
        def __init__(self):self.pid=next(next_pid);self.returncode=None
        def wait(self):opened.discard(self.pid);self.returncode=0;return 0
        def poll(self):return self.returncode
    class Monitor:
        def wait(self,process,timeout):return next(answers)
        def close(self):events.append('close_monitor')
    def free(port):
        assert not opened
        if fail_free:raise RuntimeError('already owned by PID(s) [1234]')
    def launch(cmd,**kw):
        assert not opened and kw['start_new_session']
        assert cmd[:4]==['ros2','launch','pi_esp32_bridge','usb_serial_bridge.launch.py']
        process=Process();opened.add(process.pid);events.append(('launch',process.pid));return process
    def stop(process,emit):
        opened.discard(process.pid);process.returncode=0;events.append(('stop',process.pid))
    result=guard.startup(Path('/TEST_ONLY/ttyUSB0'),tmp_path,tmp_path/'ready.json',
                         monitor_factory=Monitor,launcher=launch,free_port=free,stop=stop)
    import json
    return result,events,json.loads((tmp_path/'ready.json').read_text())


def test_retry_stops_and_closes_old_owner_before_next_launch(tmp_path):
    code,events,state=run_supervisor(tmp_path,[{'ready':False,'reasons':['no odom']},{'ready':True}])
    assert code==0 and state['attempt']==2
    assert events.index(('stop',90000))<events.index(('launch',90001))


def test_exhaustion_is_bounded_and_never_ready(tmp_path):
    code,events,state=run_supervisor(tmp_path,[{'ready':False,'reasons':['no IMU']}]*3)
    assert code==4 and not state['ready'] and state['attempts_used']==3
    assert sum(isinstance(e,tuple) and e[0]=='launch' for e in events)==3


def test_fatal_health_failure_does_not_retry(tmp_path):
    code,events,state=run_supervisor(tmp_path,[{'ready':False,'fatal':True,'reasons':['bad ROS timestamp']}])
    assert code==4 and state['attempts_used']==1


def test_foreign_serial_owner_is_not_killed_or_restarted(tmp_path):
    code,events,state=run_supervisor(tmp_path,[],fail_free=True)
    assert code==4 and '1234' in state['reasons'][0]
    assert not any(isinstance(e,tuple) for e in events)


def test_ctrl_c_cleanup_and_no_success_file(tmp_path):
    class Interrupted:
        def __iter__(self):return self
        def __next__(self):raise KeyboardInterrupt()
    code,events,state=run_supervisor(tmp_path,Interrupted())
    assert code==4 and not state['ready'] and ('stop',90000) in events


def test_serial_open_exclusive_no_baud_or_control_line_change(monkeypatch):
    import pi_esp32_bridge.cmd_vel_uart as module
    opened=[];messages=[]
    monkeypatch.setattr(module.serial,'Serial',lambda **kw:opened.append(kw) or NS())
    b=NS(ser=None,port='/TEST_ONLY/ttyUSB0',baudrate=115200,next_open_attempt=0,
         SERIAL_RETRY_PERIOD=2,rx_buffer=bytearray(b'old'),last_cmd_time=None,
         command_timeout=.5,watchdog_stop_sent=False,get_logger=lambda:NS(info=messages.append,warning=messages.append))
    CmdVelUART.open_serial(b)
    assert opened==[dict(port=b.port,baudrate=115200,timeout=0,write_timeout=.1,exclusive=True)]
    assert not b.rx_buffer


def test_unterminated_noise_logged_not_accepted_then_valid_line_recovers():
    chunks=[b'\xff'*4097,b'$R1,PING,1*00\n'];messages=[];lines=[]
    class Serial:
        @property
        def in_waiting(self):return len(chunks[0])
        def read(self,_):return chunks.pop(0)
    b=NS(ser=Serial(),rx_buffer=bytearray(),MAX_RX_BUFFER=4096,
         get_logger=lambda:NS(warning=messages.append),handle_serial_line=lines.append)
    CmdVelUART.poll_serial(b)
    assert not lines and not b.rx_buffer and 'prefix_hex=ff' in messages[0]
    CmdVelUART.poll_serial(b)
    assert lines==['$R1,PING,1*00']  # Framing only; real checksum decoder still validates.


def test_only_known_child_group_is_signaled(monkeypatch):
    signals=[]
    def killpg(pid,sig):
        assert pid==999999
        signals.append(sig)
        if sig==0:raise ProcessLookupError()
    monkeypatch.setattr(guard.os,'killpg',killpg)
    p=NS(pid=999999,poll=lambda:0,wait=lambda **kw:0)
    guard.stop_owned_process(p,lambda *a,**k:None)
    assert signals==[signal.SIGINT,0]


def test_surviving_child_refuses_retry_even_if_launch_exited(monkeypatch):
    monkeypatch.setattr(guard.os,'killpg',lambda *a:None)
    monkeypatch.setattr(guard,'live_group_members',lambda pgid:[999998])
    p=NS(pid=999999,poll=lambda:0,wait=lambda **kw:0)
    with pytest.raises(RuntimeError,match='no retry'):
        guard.stop_owned_process(p,lambda *a,**k:None,grace=0)


def test_nav_startup_still_gates_both_topics_before_lidar():
    script=(ROOT/'start_nav2_tmux.sh').read_text()
    assert script.index('tools/uart_startup_guard.py')<script.index('wait_topic_sample /odom ||')
    assert script.index('wait_topic_sample /imu/data_raw ||')<script.index('# LiDAR\n')
    assert '--attempts 3 --timeout 18' in script
    assert '--yaw 3.141592653589793' in script


def test_bounded_log_diagnostics_identify_uart_not_decoder(tmp_path):
    p=tmp_path/'attempt.log'
    p.write_text('old '*10000+'Discarding oversized unterminated UART input; prefix_hex=ffff\n')
    r=guard.uart_log_evidence(p)
    assert r['tail_bytes']==8192 and r['unterminated_input_mentions']==1
    assert r['invalid_r1_mentions']==0
