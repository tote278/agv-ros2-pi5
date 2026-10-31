"""Candidate isolation and motor/encoder/IMU/protocol preservation."""
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT/'backup'
CANDIDATE=ROOT/'candidate/esp32_robot'


def function(source, name):
    start = re.search(r'^.*\b'+name+r'\([^;\n]*\)\s*\{',source,re.M).start()
    opening=source.index('{',start); depth=1; end=opening+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}'); end+=1
    return source[start:end]


def test_motor_encoder_parser_checksum_watchdog_and_bno_byte_unchanged():
    a=(ORIGINAL/'esp32_robot.ino').read_text();b=(CANDIDATE/'esp32_robot.ino').read_text()
    for name in ('checksum','sendPayload','sendAck','sendError','parseUnsigned16',
                 'parseFiniteFloat','verifyAndExtractPayload','setMotor','stopMotors',
                 'mappingPwmForWheel','updateMotorControl','leftEncoderIsr',
                 'rightEncoderIsr','handlePacket','pollSerial','setup','loop'):
        assert function(a,name)==function(b,name),name
    assert (ORIGINAL/'bno055_uart.h').read_bytes()==(CANDIDATE/'bno055_uart.h').read_bytes()


def test_config_changes_only_sonar_confirmed_pins_and_enable_age():
    original=(ORIGINAL/'robot_config.h').read_text().splitlines()
    candidate=(CANDIDATE/'robot_config.h').read_text().splitlines()
    changed=('ROBOT_ENABLE_ULTRASONIC','ULTRASONIC_LEFT_TRIG_PIN',
        'ULTRASONIC_CENTER_TRIG_PIN','ULTRASONIC_RIGHT_TRIG_PIN','ULTRASONIC_RIGHT_ECHO_PIN')
    a=[l for l in original if not any(k in l for k in changed)]
    b=[l for l in candidate if not any(k in l for k in changed)
       and 'ULTRASONIC_MAX_AGE_MS' not in l and 'Candidate only: maximum age' not in l]
    assert a==b
    for name,pin in [('LEFT_TRIG',13),('LEFT_ECHO',36),('CENTER_TRIG',21),
                     ('CENTER_ECHO',39),('RIGHT_TRIG',22),('RIGHT_ECHO',23)]:
        assert f'ULTRASONIC_{name}_PIN = {pin};' in '\n'.join(candidate)


def test_no_waiting_or_motion_publish_in_sonar_driver():
    driver=(CANDIDATE/'ultrasonic_driver.h').read_text()
    # Remove comments; the comment explicitly says never pulseIn()/delay().
    code=re.sub(r'//[^\n]*','',driver)
    assert not re.search(r'\b(pulseIn|delay|delayMicroseconds|analogWrite|setMotor)\s*\(',code)


def test_live_original_sources_untouched():
    for name in ('esp32_robot.ino','robot_config.h','bno055_uart.h'):
        assert Path('/home/nhomtote/esp32_robot',name).read_bytes()==(ORIGINAL/name).read_bytes()
