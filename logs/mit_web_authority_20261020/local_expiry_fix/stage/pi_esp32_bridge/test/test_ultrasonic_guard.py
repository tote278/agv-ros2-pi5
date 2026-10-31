"""Offline safety tests: fake clock/serial, never connects hardware or ROS."""
import pytest
from types import SimpleNamespace as NS
from pi_esp32_bridge.ultrasonic_guard import UltrasonicGuard
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from pi_esp32_bridge.protocol import decode_frame


def healthy():
    t=[0.];g=UltrasonicGuard(lambda:t[0],hardware_verified=True)  # Test-only commissioning.
    for n in range(25):
        t[0]=n*.05;g.update((1000.,800.,900.))
    return g,t


def test_three_channels_meters_stable_release_requires_ack():
    g,t=healthy();s=g.snapshot()
    assert s['blocked'] and s['releasable']
    assert [c['distance_m'] for c in s['channels'].values()]==[1.,.8,.9]
    assert g.acknowledge() and g.allow_motion()


def test_unverified_hardware_never_unlocks_even_with_three_positive_numbers():
    g,t=healthy();g.hardware_verified=False
    assert g.snapshot()['blocked'] and not g.acknowledge()
    assert 'HARDWARE_UNVERIFIED' in g.snapshot()['reason']


@pytest.mark.parametrize('value,state',[(49.,'DANGER'),(1.,'DANGER'),(50.,'CAUTION'),(199.,'CAUTION'),
    (-1.,'INVALID'),(0.,'INVALID'),(float('nan'),'INVALID'),(float('inf'),'INVALID'),(5000.,'INVALID')])
def test_one_fault_blocks_all_motion_immediately(value,state):
    g,t=healthy();assert g.acknowledge()
    g.update((value,800.,900.))
    assert g.snapshot()['channels']['left']['state']==state
    assert not g.allow_motion() and not g.acknowledge()


def test_noise_hysteresis_multi_hazard_and_no_auto_resume():
    g,t=healthy();g.acknowledge()
    for values in [(49.,49.,1000.),(51.,51.,1000.),(1000.,1000.,1000.)]:
        t[0]+=.05;g.update(values);assert not g.allow_motion()
    assert not g.acknowledge()
    for n in range(21):t[0]+=.05;g.update((1000.,1000.,1000.))
    assert not g.allow_motion()  # Healthy alone never resumes.
    assert g.acknowledge() and g.allow_motion()


def test_timeout_unavailable_stale_and_recovery_require_new_window():
    g=UltrasonicGuard();assert not g.allow_motion() and not g.acknowledge()
    g,t=healthy();g.acknowledge();t[0]+=.501
    assert not g.allow_motion()
    assert all(c['state']=='STALE' for c in g.snapshot()['channels'].values())
    g.update((1000.,1000.,1000.));assert not g.acknowledge()


def adapter(g):
    writes=[]
    def write(packet):
        writes.append(packet)
        return len(packet)  # Match pyserial's successful full-write contract.
    node=NS(ser=NS(write=write),ultrasonic_guard=g,
        tx_sequence=0,mapping_pwm=120,latest_command=(0.,0.),last_cmd_time=None,
        get_logger=lambda:NS(debug=lambda *_:None,error=lambda *_:None))
    node.next_sequence=lambda:CmdVelUSB.next_sequence(node)
    node.send_command=lambda v,w:CmdVelUSB.send_command(node,v,w)
    return node,writes


def test_actual_uart_encoding_blocks_nav2_turn_reverse_and_allows_zero():
    g,t=healthy();n,writes=adapter(g)
    for command in [(.1,0),(-.08,0),(0,.3),(0,0)]:n.send_command(*command)
    assert all(decode_frame(p).fields[:2]==('0.0000','0.0000') for p in writes)
    g.acknowledge();n.send_command(.1,0)
    assert decode_frame(writes[-1]).fields[0]=='0.1000'
    g.update((40.,1000.,1000.));n.latest_command=(.1,0)
    CmdVelUSB.ultrasonic_stop_timer(n)
    assert decode_frame(writes[-1]).fields[:2]==('0.0000','0.0000')
    assert n.latest_command==(0.,0.) and n.last_cmd_time is None
    count=len(writes);CmdVelUSB.ultrasonic_stop_timer(n);assert len(writes)==count


def test_stale_during_navigation_is_zeroed_before_watchdog_timeout():
    g,t=healthy();g.acknowledge();n,writes=adapter(g);n.latest_command=(.1,0)
    t[0]+=.501;CmdVelUSB.ultrasonic_stop_timer(n)
    assert decode_frame(writes[-1]).fields[:2]==('0.0000','0.0000')


def test_acknowledge_clears_old_command_and_never_sends_motion():
    g,t=healthy();n,writes=adapter(g);n.latest_command=(.1,.3)
    response=CmdVelUSB.ultrasonic_acknowledge(n,None,NS())
    assert response.success and n.latest_command==(0.,0.) and not writes
