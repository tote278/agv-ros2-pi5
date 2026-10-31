"""SYNTHETIC_TEST_ONLY captured-window contracts; never certify hardware."""
import copy
import importlib.util
from pathlib import Path
import pytest


@pytest.fixture
def module():
    path=Path(__file__).resolve().parents[1]/'uart_stationary_validation.py'
    assert path.exists(), 'stationary review validator missing'
    spec=importlib.util.spec_from_file_location('stationary_validator',path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod


def recording():
    samples={k:[[100+i*.05, 1000+i*.05] for i in range(25)] for k in ('odom','imu')}
    guard={'hardware_verified':False,'blocked':True,'latched':True,
           'measurement_age_verified':True,'transport_delay_sec':0.,
           'measurement_sequence':24,'esp32_uptime_ms':2200,
           'channels':{k:{'source_state':'VALID','state':'VALID','age_sec':.1,'distance_m':.4}
                       for k in ('left','center','right')},
           'uart':{'command_protocol':'R1','esp32_error_count':0,'stop_confirmation_pending':False}}
    return {'schema_version':1,'provenance':'LIVE_READONLY_ROS','operator':{
        'motor_power_off_confirmed':True,'approval_id':'MOCK_ONLY'},
        'port':{'path':'/dev/ttyUSB0','by_id':'usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0',
                'owners':[{'pid':123,'cmd_vel_usb_process':True}]},
        'publishers':{'/odom':['cmd_vel_usb'],'/imu/data_raw':['cmd_vel_usb'],
                      '/tf':['ekf_filter_node','slam_toolbox']},
        'tf_frames':{'odom->base_link':['ekf_filter_node@gid_EKF'],'map->odom':['slam_toolbox@gid_SLAM']},
        'now_mono':101.2,'samples':samples,'values':{k:[True if k=='safety' else 0,101.2]
            for k in ('safety','rpm_left','rpm_right','pwm_left','pwm_right')},
        'status_records':[{'received_mono':101+i*.1,'status':dict(guard,
            measurement_sequence=20+i*2,esp32_uptime_ms=2000+i*100)} for i in range(3)],
        'nonzero_cmd_count':0,'log_review':{'current_owner_confirmed':True,
            'encoder_discontinuities':0,'too_long':0,'invalid_r1':0,'io_errors':0}}


def test_stationary_evidence_is_reviewable_but_never_motion_grant(module):
    result=module.assess(recording())
    assert result['state']=='STATIONARY_EVIDENCE_REVIEWABLE'
    assert result['reasons']==[]
    assert result['grants']=={'hardware_verified':False,'arm':False,'motion':False}


@pytest.mark.parametrize('fault',['missing_uart_patch','pending_stop','wire_error','duplicate_bridge',
    'bridge_tf','duplicate_frame','wrong_usb','two_serial_owners','moving','stale','duplicate_ust',
    'reboot','encoder_fault','no_motor_off','bad_log_epoch','synthetic','nan','unsafe_int'])
def test_invalid_window_stays_no_go(module,fault):
    d=recording();g=d['status_records'][-1]['status']
    if fault=='missing_uart_patch':g.pop('uart')
    elif fault=='pending_stop':g['uart']['stop_confirmation_pending']=True
    elif fault=='wire_error':g['uart']['esp32_error_count']=1
    elif fault=='duplicate_bridge':d['publishers']['/odom'].append('cmd_vel_usb')
    elif fault=='bridge_tf':d['publishers']['/tf'].append('cmd_vel_usb')
    elif fault=='duplicate_frame':d['tf_frames']['odom->base_link'].append('gid_OTHER')
    elif fault=='wrong_usb':d['port']['by_id']='sllidar_C1'
    elif fault=='two_serial_owners':d['port']['owners'].append({'pid':456,'cmd_vel_usb_process':True})
    elif fault=='moving':d['nonzero_cmd_count']=1
    elif fault=='stale':g['channels']['left']['age_sec']=.8
    elif fault=='duplicate_ust':g['measurement_sequence']=22
    elif fault=='reboot':g['esp32_uptime_ms']=3
    elif fault=='encoder_fault':d['log_review']['encoder_discontinuities']=1
    elif fault=='no_motor_off':d['operator']['motor_power_off_confirmed']=False
    elif fault=='bad_log_epoch':d['log_review']['current_owner_confirmed']=False
    elif fault=='synthetic':d['provenance']='SYNTHETIC_TEST_ONLY'
    elif fault=='nan':d['now_mono']=float('nan')
    elif fault=='unsafe_int':g['measurement_sequence']=True
    assert module.assess(d)['state']=='NO_GO'


def full_window():
    d=recording();d['now_mono']=104.95
    d['samples']={k:[[100+i*.05,1000+i*.05] for i in range(100)] for k in ('odom','imu')}
    d['values']={k:[True if k=='safety' else 0,104.95] for k in d['values']}
    baseline=d['status_records'][0]['status']
    d['status_records']=[{'received_mono':100+i*.2,'status':dict(copy.deepcopy(baseline),
        measurement_sequence=100+i*4,esp32_uptime_ms=10000+i*200)} for i in range(25)]
    return d


def test_full_captured_window_checks_age_at_each_observation_not_final_wall_time(module):
    result=module.assess(full_window())
    assert result['state']=='STATIONARY_EVIDENCE_REVIEWABLE',result['reasons']


def test_latest_measurement_must_remain_fresh_after_recording(module):
    d=full_window();d['now_mono']+=.41
    assert module.assess(d)['state']=='NO_GO'


def test_status_backlog_cannot_pass_whole_window_review(module):
    d=full_window()
    for i,row in enumerate(d['status_records']):row['status']['esp32_uptime_ms']=10000+i
    assert module.assess(d)['state']=='NO_GO'


def test_saved_invalid_sample_fault_stays_blocked_without_claiming_motion(module):
    d=recording();d['sample_fault']='odom: invalid ROS sample timestamp'
    assert d['nonzero_cmd_count']==0
    assert module.assess(d)['state']=='NO_GO'
