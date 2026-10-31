"""Offline candidate UART -> parser -> guard -> SI/Web; no ROS node/serial."""
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from pi_esp32_bridge.protocol import decode_frame, encode_frame, ProtocolError, parse_telemetry
from pi_esp32_bridge.ultrasonic_measurements import parse_measurements
from pi_esp32_bridge.ultrasonic_guard import UltrasonicGuard
from pi_esp32_bridge.cmd_vel_usb import CmdVelUSB
from test_ultrasonic_diagnostics import node_fixture


def packet(sequence=0, uptime=1000, values=(324., 800., 900.),
           states=(1, 1, 1), ages=(100, 50, 0)):
    fields = [uptime]
    for value, state, age in zip(values, states, ages):
        fields.extend((value, state, age))
    return decode_frame(encode_frame('UST', sequence, fields))


def test_protocol_three_measurements_mm_to_si_and_source_age():
    p = parse_measurements(packet())
    assert p.values_mm == (324., 800., 900.) and p.ages_ms == (100, 50, 0)
    now = [0.]; g = UltrasonicGuard(lambda: now[0])
    assert g.update_measurements(p)
    s = g.snapshot()
    assert s['channels']['left']['distance_m'] == .324
    assert s['channels']['left']['age_sec'] == .1
    assert s['measurement_age_verified'] and s['blocked'] and not g.acknowledge()


@pytest.mark.parametrize('values,states,ages', [
    ((0.,800.,900.),(1,1,1),(0,0,0)),
    ((-1.,800.,900.),(1,1,1),(0,0,0)),
    ((5000.,800.,900.),(1,1,1),(0,0,0)),
    ((324.,800.,900.),(1,1,1),(401,0,0)),
    ((-1.,800.,900.),(0,1,1),(0,0,0)),
    ((324.,800.,900.),(2,1,1),(0,0,0)),
    ((-1.,800.,900.),(4,1,1),(400,0,0)),
    ((-1.,800.,900.),(5,1,1),(0,0,0)),
    ((324.,800.,900.),(1,1,1),(-1,0,0)),
    ((324.,800.,900.),(1,1,1),(0x100000000,0,0)),
])
def test_invalid_companion_rejected(values, states, ages):
    with pytest.raises(ProtocolError):
        parse_measurements(packet(values=values, states=states, ages=ages))


@pytest.mark.parametrize('status,age,state', [(0,0xffffffff,'UNAVAILABLE'),
    (2,0,'INVALID'), (3,0,'INVALID'), (4,401,'STALE')])
def test_no_response_invalid_timeout_stale_not_clear(status, age, state):
    g = UltrasonicGuard()
    g.update_measurements(parse_measurements(packet(values=(-1.,800.,900.),
        states=(status,1,1), ages=(age,0,0))))
    assert g.snapshot()['channels']['left']['state'] == state
    assert not g.allow_motion()


def test_measurement_age_does_not_restart_from_repeated_tel_or_positive_number():
    now = [0.]; n, _ = node_fixture(); n.ultrasonic_guard = UltrasonicGuard(lambda: now[0])
    CmdVelUSB.handle_serial_line(n, encode_frame('UST',0,
        (1000,324.,1,400,800.,1,300,900.,1,200)).decode())
    now[0] = .101
    CmdVelUSB.handle_serial_line(n, encode_frame('TEL',1,
        (1101,0,0,0.,0.,324.,800.,900.,1,0xffffffff,0,0,120,1000)).decode())
    assert n.ultrasonic_guard.snapshot()['channels']['left']['state'] == 'STALE'
    assert not n.ultrasonic_guard.allow_motion()


def test_critical_hysteresis_no_automatic_resume_and_watchdog_uart_zero():
    from test_ultrasonic_guard import adapter
    now = [0.]; g = UltrasonicGuard(lambda:now[0], hardware_verified=True)  # MOCK ONLY
    for i in range(24):
        now[0] = i*.05
        g.update_measurements(parse_measurements(packet(sequence=i, uptime=1000+i*50)))
    assert g.acknowledge()
    g.update_measurements(parse_measurements(packet(sequence=24, uptime=2200,
        values=(49.,49.,900.), ages=(0,0,0))))
    n,writes = adapter(g); n.latest_command=(.1,0.)
    CmdVelUSB.ultrasonic_stop_timer(n)
    assert decode_frame(writes[-1]).fields[:2] == ('0.0000','0.0000')
    assert n.latest_command==(0.,0.) and not g.allow_motion()
    for i, value in enumerate((51.,49.,50.,1000.),start=25):
        g.update_measurements(parse_measurements(packet(sequence=i,uptime=1000+i*50,
            values=(value,800.,900.),ages=(0,0,0))))
        assert not g.allow_motion()


def test_packet_order_and_rollover_fail_closed():
    now = [0.]; g = UltrasonicGuard(lambda:now[0])
    g.update_measurements(parse_measurements(packet(sequence=65535, uptime=0xfffffff0)))
    assert g.update_measurements(parse_measurements(packet(sequence=0,uptime=34)))
    assert not g.update_measurements(parse_measurements(packet(sequence=0,uptime=34)))
    assert not g.acknowledge() and not g.allow_motion()
    assert not g.update_measurements(parse_measurements(packet(sequence=65535,uptime=0xfffffff0)))


def test_hello_clears_measurements_epoch_and_keeps_commissioning_false():
    n,_ = node_fixture()
    CmdVelUSB.handle_serial_line(n,encode_frame('UST',5,(1000,800.,1,0,800.,1,0,800.,1,0)).decode())
    CmdVelUSB.handle_serial_line(n,encode_frame('HELLO',0,('esp32_robot',2,'111',1000,8,110,120,140)).decode())
    assert n.ultrasonic_guard.latched and not n.ultrasonic_guard.hardware_verified
    assert not n.ultrasonic_guard.measurement_mode
    assert all(c['state']=='UNAVAILABLE' for c in n.ultrasonic_guard.snapshot()['channels'].values())


def test_actual_candidate_serializer_frames_parse_unchanged_tel_and_new_ust():
    source=Path(__file__).resolve().parents[3]/'logs/ultrasonic_firmware_prep_20261012_0725/host_uart_fixture.txt'
    frames=[decode_frame(line) for line in source.read_text().splitlines()]
    tel=[parse_telemetry(f) for f in frames if f.frame_type=='TEL']
    ust=[parse_measurements(f) for f in frames if f.frame_type=='UST']
    assert tel and ust and all(len(f.fields)==14 for f in frames if f.frame_type=='TEL')
    assert ust[-1].values_mm[0]<50 and ust[-1].states==('VALID','VALID','VALID')
    assert tel[-1].ultrasonic_left_mm == ust[-1].values_mm[0]
    assert all(p.safety_stop and p.pwm_left==p.pwm_right==0 for p in tel)


def test_web_uses_measurement_age_not_fresh_tel_and_cm_conversion():
    from web_ultrasonic import channels_from_telemetry
    g=UltrasonicGuard()
    g.update_measurements(parse_measurements(packet()))
    s=g.snapshot()
    channels=channels_from_telemetry({},s,.01)
    assert channels['left']['distance_m']*100 == pytest.approx(32.4)
    assert channels['left']['age_sec']>=.11
    channels=channels_from_telemetry({},s,.6)
    assert all(c['state']=='STALE' and c['distance_m'] is None for c in channels.values())


def test_actual_bridge_legacy_mm_and_si_m_adapters_and_timestamp_same_source():
    n,observed=node_fixture()
    CmdVelUSB.handle_serial_line(n,encode_frame('UST',0,(1000,324.,1,100,800.,1,50,48.,1,0)).decode())
    CmdVelUSB.handle_serial_line(n,encode_frame('TEL',0,
        (1000,0,0,0.,0.,324.,800.,48.,1,0xffffffff,0,0,120,1000)).decode())
    assert observed['ultrasonic_left']==[324.] and observed['si_left']==pytest.approx([.324])
    assert observed['ultrasonic_right']==[48.] and observed['si_right']==pytest.approx([.048])
    s=n.ultrasonic_guard.snapshot()
    assert s['esp32_uptime_ms']==1000 and s['channels']['left']['sampled_uptime_ms']==900
    assert s['channels']['right']['state']=='DANGER' and s['blocked']


def test_missing_companion_never_claims_measurement_freshness_or_unlocks():
    n,_=node_fixture()
    CmdVelUSB.handle_serial_line(n,encode_frame('TEL',0,
        (1000,0,0,0.,0.,324.,800.,900.,1,0xffffffff,0,0,120,1000)).decode())
    s=n.ultrasonic_guard.snapshot()
    assert not s['measurement_age_verified'] and s['blocked'] and not s['hardware_verified']


def test_corrupt_ust_checksum_never_changes_samples_or_commissioning():
    n,_=node_fixture()
    raw=encode_frame('UST',0,(1000,324.,1,0,800.,1,0,900.,1,0)).decode()
    CmdVelUSB.handle_serial_line(n,raw.replace('324.','924.'))
    assert not n.ultrasonic_guard.measurement_mode
    assert not n.ultrasonic_guard.hardware_verified and not n.ultrasonic_guard.acknowledge()


def test_unavailable_stays_unavailable_on_web_not_false_zero():
    from web_ultrasonic import channels_from_telemetry
    g=UltrasonicGuard()
    g.update_measurements(parse_measurements(packet(values=(-1.,800.,900.),
        states=(0,1,1), ages=(0xffffffff,50,0))))
    c=channels_from_telemetry({},g.snapshot(),.01)['left']
    assert c['state']=='UNAVAILABLE' and c['distance_m'] is None and c['age_sec'] is None


def test_observed_uart_backlog_1p838_seconds_is_stale_not_fresh():
    # Real approved pause: host advanced ~2.688s, cached UST advanced 850ms.
    now = [0.]; g = UltrasonicGuard(lambda: now[0])
    g.update_measurements(parse_measurements(packet(sequence=57314, uptime=2865774)))
    now[0] = 2.688
    g.update_measurements(parse_measurements(packet(sequence=57331, uptime=2866624)))
    s = g.snapshot()
    assert all(c['state']=='STALE' and c['distance_m'] is None for c in s['channels'].values())
    assert s['transport_delay_sec'] == pytest.approx(1.838)
    assert s['channels']['left']['age_sec'] == pytest.approx(1.938)
    assert s['blocked'] and not g.acknowledge()


def test_uart_backlog_zeroes_fake_uart_and_catchup_never_auto_resumes():
    from test_ultrasonic_guard import adapter
    now = [0.]; g = UltrasonicGuard(lambda: now[0], hardware_verified=True)  # MOCK ONLY
    for i in range(25):
        now[0] = i*.05
        g.update_measurements(parse_measurements(packet(sequence=i, uptime=1000+i*50)))
    assert g.acknowledge()
    node, writes = adapter(g); node.latest_command=(.1, 0.)
    now[0] = 3.8
    g.update_measurements(parse_measurements(packet(sequence=25, uptime=2250)))
    assert not g.allow_motion()
    CmdVelUSB.ultrasonic_stop_timer(node)
    assert decode_frame(writes[-1]).fields[:2] == ('0.0000','0.0000')
    # Backlog retains all packet identities; only measurement age is corrected.
    for i in range(26,77):
        now[0] += .001
        assert g.update_measurements(parse_measurements(packet(sequence=i,uptime=1000+i*50)))
    s=g.snapshot()
    assert s['measurement_sequence']==76 and s['transport_delay_sec'] < .1
    assert all(c['state']=='VALID' for c in s['channels'].values())
    assert s['blocked'] and not g.allow_motion() and not g.acknowledge()


def test_uart_backlog_age_adds_source_age_and_monotonic_wait():
    now=[0.];g=UltrasonicGuard(lambda:now[0])
    g.update_measurements(parse_measurements(packet()))
    now[0]=2.6
    g.update_measurements(parse_measurements(packet(sequence=1,uptime=1050)))
    now[0]=2.7
    s=g.snapshot()
    assert s['channels']['left']['age_sec']==pytest.approx(2.75)
    assert s['channels']['left']['transport_delay_sec']==pytest.approx(2.55)
    assert s['channels']['left']['sampled_uptime_ms']==950


def test_uart_backlog_handles_uptime_rollover_without_resetting_delay():
    now=[0.];g=UltrasonicGuard(lambda:now[0])
    g.update_measurements(parse_measurements(packet(sequence=65535,uptime=0xfffffff0)))
    now[0]=2.6
    assert g.update_measurements(parse_measurements(packet(sequence=0,uptime=34)))
    assert g.snapshot()['transport_delay_sec']==pytest.approx(2.55)
    assert all(c['state']=='STALE' for c in g.snapshot()['channels'].values())
    assert not g.update_measurements(parse_measurements(packet(sequence=0,uptime=34)))
    assert g.snapshot()['transport_delay_sec']==pytest.approx(2.55)


def test_web_fresh_rpc_cannot_make_uart_backlog_fresh():
    from web_ultrasonic import channels_from_telemetry
    now=[0.];g=UltrasonicGuard(lambda:now[0])
    g.update_measurements(parse_measurements(packet()))
    now[0]=2.6
    g.update_measurements(parse_measurements(packet(sequence=1,uptime=1050)))
    channels=channels_from_telemetry({},g.snapshot(),.0)  # Brand-new status RPC.
    assert all(c['state']=='STALE' and c['distance_m'] is None for c in channels.values())


def test_healthy_ust_transport_jitter_is_bounded_without_age_filtering():
    now=[0.];g=UltrasonicGuard(lambda:now[0])
    for i in range(500):
        now[0]=i*.05+(.02 if i%2 else 0.)
        assert g.update_measurements(parse_measurements(packet(sequence=i,uptime=1000+i*50)))
        s=g.snapshot()
        assert 0<=s['transport_delay_sec']<=.021
        assert all(c['state']=='VALID' for c in s['channels'].values())
    assert g.snapshot()['blocked']  # Production commissioning remains false.
