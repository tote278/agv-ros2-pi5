"""Stop-handshake timing only, no ROS, serial or physical-sensor operation."""
import threading
import time
from types import SimpleNamespace as NS
import agv_mobile_api as api


def test_ack_before_firmware_stop_flag_does_not_issue_capability(monkeypatch):
    now=time.monotonic()
    local={'ident':'a'*32,'token':'TEST_ONLY','grant_phase':'WAIT_STOP',
        'grant_deadline':now+3,'expires':now+300,'stop_baseline':now-1,
        'identity':{'uid':1000,'pid':123,'start_ticks':'123','tty':'/dev/pts/9'}}
    value={'safety_stop':False,'esp32':{'telemetry':{
        'pwm_left':{'available':True,'value':0},'pwm_right':{'available':True,'value':0}}},
        'robot_safety':{'fresh':True,'status':{'core_telemetry_fresh':True,
            'context':{'TEST_ONLY':'NO_REAL_BOOT'},
            'uart':{'command_protocol':'R1','stop_confirmation_pending':False},
            'stop_transaction':{'last_stop_sent_mono':now-.02,'last_stop_ack_mono':now-.01}}}}
    r=NS(command_lock=threading.RLock(),local_keyboard=local,
        operator_owner_valid=lambda _:True,bridge=NS(snapshot=lambda:value),
        local_keyboard_key=b'TEST_ONLY_KEY_32_BYTES___________')
    def forbidden_write(*_):raise ValueError('TEST_ONLY: file write forbidden before STOP flag')
    monkeypatch.setattr(api,'write_private_new',forbidden_write)
    api.Runtime.advance_local_keyboard(r)
    assert local['grant_phase']=='WAIT_STOP'
