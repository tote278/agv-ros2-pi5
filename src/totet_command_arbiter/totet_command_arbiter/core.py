"""Bounded, fail-closed command lease. No ROS, serial or hardware authority."""
import math
import re

SOURCES = ('WEB', 'KEYBOARD', 'NAV2')
LEASE = re.compile(r'^[0-9a-f]{32}$')


def finite(value):
    try:return type(value) in (int, float) and math.isfinite(value)
    except (OverflowError, TypeError, ValueError):return False


class LeaseMux:
    def __init__(self, clock):
        self.clock = clock
        self.last_now = None
        self.phase = 'IDLE'
        self.source = self.lease_id = None
        self.pending = None
        self.authority_until = self.switch_at = self.armed_at = 0.
        self.control_seq = self.input_seq = 0
        self.armed = self.was_armed = self.healthy = False
        self.frame = None
        self.used = set()
        self.reason = 'No operator source selected'

    def _now(self):
        now = self.clock()
        if not finite(now) or now < 0 or self.last_now is not None and now < self.last_now:
            self.stop('Invalid/backwards clock')
            return None
        self.last_now = now
        return now

    def stop(self, reason='STOP'):
        self.phase = 'STOPPED'
        self.source = self.lease_id = self.pending = self.frame = None
        self.armed = self.was_armed = False
        self.authority_until = 0.
        self.reason = str(reason)[:160]

    def select(self, source, lease_id, sequence):
        now = self._now()
        if (now is None or source not in SOURCES or not isinstance(lease_id, str)
                or not LEASE.fullmatch(lease_id) or lease_id in self.used
                or len(self.used) >= 128 or type(sequence) is not int or not 1 <= sequence < 2**31):
            return False
        self.used.add(lease_id)
        self.phase, self.pending = 'SWITCHING', (source, lease_id)
        self.source = self.lease_id = self.frame = None
        self.control_seq, self.input_seq = sequence, 0
        self.armed = self.was_armed = False
        self.switch_at, self.authority_until = now, now+.3
        self.reason = 'Waiting for a new STOP ACK and stationary telemetry'
        return True

    def renew(self, source, lease_id, sequence, *, armed):
        now = self._now()
        identity = self.pending if self.phase == 'SWITCHING' else (self.source, self.lease_id)
        if (now is None or now >= self.authority_until or identity != (source, lease_id)
                or type(sequence) is not int or not self.control_seq < sequence < 2**31
                or type(armed) is not bool):
            return False
        self.control_seq, self.authority_until = sequence, now+.3
        if self.was_armed and not armed:
            self.stop('ARM withdrawn')
            return True
        if self.phase != 'SWITCHING':
            if armed and not self.armed:
                self.armed_at, self.frame = now, None
            self.armed = armed
            self.was_armed |= armed
        return True

    def ingest(self, source, lease_id, sequence, sent_at, linear, angular):
        now = self._now()
        if (now is None or self.phase != 'SELECTED' or (source, lease_id) != (self.source, self.lease_id)
                or not self.armed or not self.healthy or now >= self.authority_until):
            return False
        if not finite(sent_at) or not -.05 <= now-sent_at <= .25 or sent_at < self.armed_at:
            return False
        if type(sequence) is not int or not self.input_seq < sequence < 2**31:
            self.stop('Duplicate/reordered command')
            return False
        if not finite(linear) or not finite(angular) or not -.08 <= linear <= .20 or abs(angular) > .30:
            self.stop('Invalid/unbounded velocity')
            return False
        self.input_seq = sequence
        # Accepted WEB/NAV2 ZERO ends motion input, not valid session authority.
        # A missing NONZERO input still hits the unchanged .25s deadman below.
        self.frame = None if source in ('WEB','NAV2') and linear==angular==0. else (sent_at, float(linear), float(angular))
        return True

    def tick(self, *, healthy=False, stationary=False, stop_ack_at=None):
        now = self._now()
        self.healthy = healthy is True
        if now is None:
            return (0., 0.)
        if self.phase not in ('SWITCHING', 'SELECTED'):
            return (0., 0.)
        if now >= self.authority_until:
            self.stop('Operator lease/connection expired')
            return (0., 0.)
        if self.phase == 'SWITCHING':
            if now-self.switch_at >= 2.:
                self.stop('STOP transition timeout')
            elif stationary is True and finite(stop_ack_at) and self.switch_at <= stop_ack_at <= now:
                self.source, self.lease_id = self.pending
                self.pending, self.phase = None, 'SELECTED'
                self.reason = 'Selected; requires ARM, safety and fresh input'
            return (0., 0.)
        if self.armed and not self.healthy:
            self.stop('Commissioning/sensor/graph safety lost')
            return (0., 0.)
        if not self.armed:
            self.frame = None
            return (0., 0.)
        if self.frame is None:
            # Idle authority is zero; the input deadman starts with the first frame.
            return (0., 0.)
        if now-self.frame[0] >= .25:
            self.stop('Command deadman expired')
            return (0., 0.)
        return self.frame[1:]

    def snapshot(self):
        now = self._now()
        return {'version': 1, 'phase': self.phase, 'active_source': self.source,
                'requested_source': self.pending[0] if self.pending else None,
                'pending_lease_id': self.pending[1] if self.pending else None,
                'lease_id': self.lease_id, 'armed': self.armed,
                'lease_age_remaining_sec': max(0., self.authority_until-now) if now is not None else 0.,
                'reason': self.reason}
