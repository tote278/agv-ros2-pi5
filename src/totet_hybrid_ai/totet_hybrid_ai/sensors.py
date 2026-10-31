"""Latest-only sensor storage. ROS clocks and monotonic clocks are not subtracted."""
from dataclasses import dataclass
import math


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def planar_yaw(q):
    if len(q) != 4 or not all(finite(v) for v in q):
        raise ValueError('INVALID_QUATERNION')
    x, y, z, w = q
    if abs(sum(v*v for v in q)-1) > .01 or abs(x) > .001 or abs(y) > .001:
        raise ValueError('UNVERIFIED_NONPLANAR_FRAME')
    return math.atan2(2*w*z, 1-2*z*z)


@dataclass
class Sample:
    data: object
    stamp: float | None
    frame: str
    received: float
    valid: bool
    reason: str
    source_age: float | None


class SensorStore:
    def __init__(self, max_age=.5, sync_window=.2):
        if not finite(max_age) or not 0 < max_age <= 5 or not 0 < sync_window <= max_age:
            raise ValueError('INVALID_TIMING_CONFIG')
        self.max_age, self.sync_window = max_age, sync_window
        self.samples, self.graph, self.counts = {}, {}, {}
        self.replaced = 0
        self.stamp_highwater = {}

    def set_graph(self, name, count, type_match=True, qos_compatible=True):
        self.graph[name] = (count, type_match, qos_compatible)

    def update(self, name, data, stamp, frame, now, valid=True, reason='', source_age=None, ros_now=None):
        old = self.samples.get(name)
        if old is not None:
            self.replaced += 1
        watermark = self.stamp_highwater.get(name)
        if stamp is not None and finite(stamp) and watermark is not None and stamp <= watermark:
            valid, reason = False, 'REORDERED_OR_REPEATED_HEADER'
        if ros_now is not None and (not finite(ros_now) or (finite(stamp) and stamp > ros_now+.05)):
            valid, reason = False, 'CLOCK_JUMP_OR_FUTURE_HEADER'
        if stamp is None and not finite(source_age):
            valid, reason = False, 'UNVERIFIED_MEASUREMENT_AGE'
        if stamp is not None and (not finite(stamp) or stamp <= 0):
            valid, reason = False, 'INVALID_HEADER_TIMESTAMP'
        if not finite(now) or (source_age is not None and (not finite(source_age) or source_age < 0)):
            valid, reason = False, 'INVALID_RECEIPT_OR_SOURCE_AGE'
        if valid and stamp is not None: self.stamp_highwater[name] = stamp
        self.samples[name] = Sample(data, stamp, frame, now, valid, reason, source_age)
        self.counts[name] = self.counts.get(name, 0) + 1

    def health(self, name, publishers=None, now=None, ros_now=None):
        count, match, qos = self.graph.get(name, (None, True, True))
        if publishers is not None:
            count = publishers
        sample = self.samples.get(name)
        result = dict(state='WAITING', reason='NO_SAMPLE', age_sec=None, header_age_sec=None,
                      frame=sample.frame if sample else None, samples=self.counts.get(name, 0),
                      publishers=count, valid=False)
        if count == 0:
            return {**result, 'state': 'ABSENT', 'reason': 'NO_PUBLISHER'}
        if not match or not qos:
            return {**result, 'state': 'INVALID', 'reason': 'TYPE_MISMATCH' if not match else 'QOS_MISMATCH'}
        if sample is None:
            return result
        if not sample.valid:
            return {**result, 'state': 'INVALID', 'reason': sample.reason}
        if not finite(now) or not finite(ros_now):
            return {**result, 'state': 'INVALID', 'reason': 'INVALID_CURRENT_CLOCK'}
        elapsed = now - sample.received
        source_age = (ros_now-sample.stamp) if sample.stamp is not None else sample.source_age + elapsed
        if elapsed < 0 or source_age < -.05:
            return {**result, 'state': 'INVALID', 'reason': 'CLOCK_JUMP_OR_FUTURE_HEADER'}
        age = max(elapsed, source_age, 0.)
        return {**result, 'state': 'STALE' if age > self.max_age else 'FRESH',
                'reason': 'AGE_EXCEEDED' if age > self.max_age else '',
                'age_sec': age, 'header_age_sec': source_age, 'valid': age <= self.max_age}

    def synchronized(self, names, now, ros_now):
        health = {n: self.health(n, None, now, ros_now) for n in names}
        if not all(h['valid'] for h in health.values()):
            return {'valid': False, 'reason': 'INPUT_NOT_FRESH', 'health': health}
        ages = [h['header_age_sec'] for h in health.values()]
        valid = bool(ages) and max(ages)-min(ages) <= self.sync_window
        return {'valid': valid, 'reason': '' if valid else 'TEMPORAL_WINDOW_EXCEEDED', 'health': health}


def sonar_measurements(packet, rpc_age):
    """Conservative source age + full RPC delay; no implied sensor mounting."""
    result = {}
    verified = isinstance(packet, dict) and packet.get('measurement_age_verified') is True
    channels = packet.get('channels', {}) if isinstance(packet, dict) else {}
    for name in ('left', 'center', 'right'):
        channel = channels.get(name, {})
        if not isinstance(channel, dict): channel = {}
        distance, age = channel.get('distance_m'), channel.get('age_sec')
        valid = (verified and channel.get('source_state') == 'VALID'
                 and finite(distance) and 0 < distance <= 4.3
                 and finite(age) and age >= 0 and finite(rpc_age) and 0 <= rpc_age <= .3)
        result[name] = {'valid': valid, 'distance_m': distance if valid else None,
                        'age_sec': age + rpc_age if valid else None,
                        'reason': '' if valid else 'UNVERIFIED_OR_INVALID_SONAR',
                        'mounting': 'UNVERIFIED', 'state': channel.get('state', 'UNAVAILABLE')}
    return result
