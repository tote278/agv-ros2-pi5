"""Optional UST companion; legacy TEL wire schema and topics stay unchanged.

Status/measurement age originate in ESP32, not in ROS publish time. A missing
companion must expire; repeated legacy TEL never renews its measurements.
"""
import math
from dataclasses import dataclass

from .protocol import ProtocolError

STATES = ('UNAVAILABLE', 'VALID', 'INVALID', 'TIMEOUT', 'STALE')


@dataclass(frozen=True)
class UltrasonicMeasurements:
    sequence: int
    uptime_ms: int
    values_mm: tuple[float, ...]
    states: tuple[str, ...]
    ages_ms: tuple[int, ...]


def parse_measurements(frame):
    if frame.frame_type != 'UST' or len(frame.fields) != 10:
        raise ProtocolError('UST requires uptime and three mm/status/age triples')
    try:
        uptime = int(frame.fields[0])
        values = tuple(float(frame.fields[1+3*i]) for i in range(3))
        states = tuple(int(frame.fields[2+3*i]) for i in range(3))
        ages = tuple(int(frame.fields[3+3*i]) for i in range(3))
    except ValueError as error:
        raise ProtocolError('UST contains invalid numbers') from error
    if not 0 <= uptime <= 0xffffffff or any(not 0 <= age <= 0xffffffff for age in ages):
        raise ProtocolError('UST timestamps must fit uint32')
    for value, state, age in zip(values, states, ages):
        if not math.isfinite(value) or state not in range(5):
            raise ProtocolError('UST invalid distance/status')
        if state == 1:
            if not 0 < value <= 4287.5 or age > 400:
                raise ProtocolError('UST VALID contradicts range/measurement age')
        elif value != -1:
            raise ProtocolError('UST invalid readings must use -1 sentinel')
        if state == 0 and age != 0xffffffff:
            raise ProtocolError('UST UNAVAILABLE must have unknown age')
        if state == 4 and age <= 400:
            raise ProtocolError('UST STALE contradicts measurement age')
    return UltrasonicMeasurements(frame.sequence, uptime, values,
                                  tuple(STATES[s] for s in states), ages)
