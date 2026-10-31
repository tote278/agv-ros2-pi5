"""Versioned, checksummed wire protocol shared by the Pi-side programs."""

from dataclasses import dataclass
import math
import re
from typing import Iterable, Union


PROTOCOL_VERSION = 'R1'
MAX_LINE_BYTES = 256
_TYPE_RE = re.compile(r'^[A-Z][A-Z0-9_]{0,15}$')
_CHECKSUM_RE = re.compile(r'^[0-9A-Fa-f]{2}$')


class ProtocolError(ValueError):
    """Raised when a serial frame is malformed or fails its checksum."""


@dataclass(frozen=True)
class Frame:
    version: str
    frame_type: str
    sequence: int
    fields: tuple[str, ...]


@dataclass(frozen=True)
class Telemetry:
    sequence: int
    uptime_ms: int
    encoder_left: int
    encoder_right: int
    rpm_left: float
    rpm_right: float
    ultrasonic_left_mm: float
    ultrasonic_center_mm: float
    ultrasonic_right_mm: float
    safety_stop: bool
    command_age_ms: int
    pwm_left: int | None
    pwm_right: int | None
    mapping_pwm: int | None
    pwm_frequency_hz: int | None


def xor_checksum(payload: Union[str, bytes]) -> int:
    raw = payload.encode('ascii') if isinstance(payload, str) else payload
    value = 0
    for byte in raw:
        value ^= byte
    return value


def _wire_field(value: object) -> str:
    if isinstance(value, bool):
        text = '1' if value else '0'
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ProtocolError('non-finite floats are not allowed')
        text = f'{value:.4f}'
    else:
        text = str(value)
    if not text or any(character in text for character in ',*$\r\n'):
        raise ProtocolError(f'invalid field: {text!r}')
    try:
        text.encode('ascii')
    except UnicodeEncodeError as error:
        raise ProtocolError('fields must contain ASCII only') from error
    return text


def encode_frame(frame_type: str, sequence: int,
                 fields: Iterable[object] = ()) -> bytes:
    if not _TYPE_RE.fullmatch(frame_type):
        raise ProtocolError(f'invalid frame type: {frame_type!r}')
    if not 0 <= sequence <= 0xFFFF:
        raise ProtocolError('sequence must be between 0 and 65535')
    parts = [PROTOCOL_VERSION, frame_type, str(sequence)]
    parts.extend(_wire_field(field) for field in fields)
    payload = ','.join(parts)
    frame = f'${payload}*{xor_checksum(payload):02X}\n'.encode('ascii')
    if len(frame) > MAX_LINE_BYTES:
        raise ProtocolError('encoded frame is too long')
    return frame


def decode_frame(line: Union[str, bytes]) -> Frame:
    if isinstance(line, bytes):
        if len(line) > MAX_LINE_BYTES:
            raise ProtocolError('frame is too long')
        try:
            text = line.decode('ascii')
        except UnicodeDecodeError as error:
            raise ProtocolError('frame is not ASCII') from error
    else:
        text = line
        if len(text.encode('utf-8')) > MAX_LINE_BYTES:
            raise ProtocolError('frame is too long')

    text = text.rstrip('\r\n')
    if not text.startswith('$') or text.count('*') != 1:
        raise ProtocolError('missing frame delimiters')
    payload, received_text = text[1:].split('*', 1)
    if not _CHECKSUM_RE.fullmatch(received_text):
        raise ProtocolError('checksum must contain exactly two hex digits')
    received = int(received_text, 16)
    expected = xor_checksum(payload)
    if received != expected:
        raise ProtocolError(
            f'checksum mismatch: received {received:02X}, expected {expected:02X}'
        )

    parts = payload.split(',')
    if len(parts) < 3 or parts[0] != PROTOCOL_VERSION:
        raise ProtocolError('unsupported protocol version')
    if not _TYPE_RE.fullmatch(parts[1]):
        raise ProtocolError('invalid frame type')
    try:
        sequence = int(parts[2], 10)
    except ValueError as error:
        raise ProtocolError('invalid sequence') from error
    if not 0 <= sequence <= 0xFFFF:
        raise ProtocolError('sequence is out of range')
    return Frame(parts[0], parts[1], sequence, tuple(parts[3:]))


def parse_telemetry(frame: Frame) -> Telemetry:
    if frame.frame_type != 'TEL':
        raise ProtocolError(f'expected TEL, got {frame.frame_type}')
    if len(frame.fields) not in (10, 14):
        raise ProtocolError(
            f'TEL must contain 10 or 14 fields, got {len(frame.fields)}'
        )
    try:
        uptime_ms = int(frame.fields[0])
        encoder_left = int(frame.fields[1])
        encoder_right = int(frame.fields[2])
        rpm_left = float(frame.fields[3])
        rpm_right = float(frame.fields[4])
        ultrasonic_left = float(frame.fields[5])
        ultrasonic_center = float(frame.fields[6])
        ultrasonic_right = float(frame.fields[7])
        safety_value = int(frame.fields[8])
        command_age_ms = int(frame.fields[9])
        if len(frame.fields) == 14:
            pwm_left = int(frame.fields[10])
            pwm_right = int(frame.fields[11])
            mapping_pwm = int(frame.fields[12])
            pwm_frequency_hz = int(frame.fields[13])
        else:
            pwm_left = None
            pwm_right = None
            mapping_pwm = None
            pwm_frequency_hz = None
    except ValueError as error:
        raise ProtocolError('TEL contains an invalid number') from error
    floats = (
        rpm_left, rpm_right, ultrasonic_left, ultrasonic_center,
        ultrasonic_right,
    )
    if not all(math.isfinite(value) for value in floats):
        raise ProtocolError('TEL contains a non-finite value')
    if uptime_ms < 0 or command_age_ms < 0:
        raise ProtocolError('TEL timestamps must be unsigned')
    if uptime_ms > 0xFFFFFFFF or command_age_ms > 0xFFFFFFFF:
        raise ProtocolError('TEL timestamps must fit uint32')
    if not (
        -(1 << 31) <= encoder_left <= (1 << 31) - 1
        and -(1 << 31) <= encoder_right <= (1 << 31) - 1
    ):
        raise ProtocolError('TEL encoder counts must fit int32')
    if safety_value not in (0, 1):
        raise ProtocolError('TEL safety flag must be 0 or 1')
    if mapping_pwm is not None:
        if not 110 <= mapping_pwm <= 140:
            raise ProtocolError('TEL mapping PWM must be between 110 and 140')
        if pwm_frequency_hz != 1000:
            raise ProtocolError('TEL PWM frequency must be 1000 Hz')
        for value in (pwm_left, pwm_right):
            if abs(value) > mapping_pwm:
                raise ProtocolError('TEL wheel PWM exceeds mapping limit')
            if value != 0 and abs(value) < 110:
                raise ProtocolError('TEL active wheel PWM is below 110')
    return Telemetry(
        sequence=frame.sequence,
        uptime_ms=uptime_ms,
        encoder_left=encoder_left,
        encoder_right=encoder_right,
        rpm_left=rpm_left,
        rpm_right=rpm_right,
        ultrasonic_left_mm=ultrasonic_left,
        ultrasonic_center_mm=ultrasonic_center,
        ultrasonic_right_mm=ultrasonic_right,
        safety_stop=bool(safety_value),
        command_age_ms=command_age_ms,
        pwm_left=pwm_left,
        pwm_right=pwm_right,
        mapping_pwm=mapping_pwm,
        pwm_frequency_hz=pwm_frequency_hz,
    )


class LineFramer:
    """Turn arbitrary serial chunks into bounded newline-terminated records."""

    def __init__(self, maximum=MAX_LINE_BYTES):
        self.maximum = maximum
        self.buffer = bytearray()

    def feed(self, chunk: bytes) -> list[bytes]:
        self.buffer.extend(chunk)
        if len(self.buffer) > self.maximum and b'\n' not in self.buffer:
            self.buffer.clear()
            raise ProtocolError('unterminated serial input is too long')
        lines = []
        while b'\n' in self.buffer:
            raw, _, remainder = self.buffer.partition(b'\n')
            self.buffer = bytearray(remainder)
            if len(raw) + 1 > self.maximum:
                raise ProtocolError('serial line is too long')
            if raw:
                lines.append(bytes(raw) + b'\n')
        return lines


@dataclass(frozen=True)
class ImuTelemetry:
    sequence: int
    uptime_ms: int
    gyro_rad_s: tuple[float, ...]
    accel_m_s2: tuple[float, ...]
    quaternion_xyzw: tuple[float, ...]
    calibration_sys: int
    calibration_gyro: int
    calibration_accel: int
    calibration_mag: int
    present: bool
    valid: bool
    age_ms: int
    status: int
    error: int
    transport_error: int
    failed_step: int
    chip_id: int


def parse_imu(frame: Frame) -> ImuTelemetry:
    """Decode the independent BNO frame; TEL format/parser is unchanged.

    Wire registers: gyro 16 LSB/dps, accel 100 LSB/(m/s2), quat 2**14.
    """
    if frame.frame_type != 'IMU' or len(frame.fields) != 23:
        raise ProtocolError('IMU requires exactly 23 fields')
    try:
        values = [int(value) for value in frame.fields]
    except ValueError as error:
        raise ProtocolError('IMU requires integer register values') from error
    uptime, *rest = values
    raw = rest[:10]
    calibration = rest[10:14]
    present, valid, age, status, error, transport_error, failed_step, chip_id = rest[14:]
    if not all(-32768 <= value <= 32767 for value in raw):
        raise ProtocolError('IMU register exceeds int16')
    if not all(0 <= value <= 0xFFFFFFFF for value in (uptime, age)):
        raise ProtocolError('IMU time exceeds uint32')
    if present not in (0, 1) or valid not in (0, 1):
        raise ProtocolError('IMU flags must be 0 or 1')
    if not all(0 <= value <= 3 for value in calibration):
        raise ProtocolError('IMU calibration fields must be 0..3')
    if not all(0 <= value <= 255 for value in
               (status, error, transport_error, failed_step, chip_id)):
        raise ProtocolError('IMU status exceeds uint8')
    if valid and (not present or chip_id != 0xA0 or error != 0 or status != 5):
        raise ProtocolError('IMU valid flag contradicts hardware status')
    return ImuTelemetry(
        frame.sequence, uptime,
        tuple(math.radians(value / 16.0) for value in raw[:3]),
        tuple(value / 100.0 for value in raw[3:6]),
        tuple(value / 16384.0 for value in raw[6:10]),
        *calibration, bool(present), bool(valid), age, status, error,
        transport_error, failed_step, chip_id,
    )
