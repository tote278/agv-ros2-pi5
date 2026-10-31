"""Read-only evidence from accepted R1 frames; never grants motion permission.

HELLO feature digits are motors/encoders/ultrasonic, NOT a binary integer.
Absence of HELLO (sent once at ESP boot) cannot prove firmware enablement.
Repeated TEL values prove reception only, not fresh sonar measurements.
"""
import math
import time

from .ultrasonic_guard import CHANNELS, MAX_RANGE_M, STALE_SEC


class UltrasonicDiagnostics:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.hello = None
        self.hello_seen = None
        self.hello_error = None
        self.telemetry_seen = None
        self.telemetry_count = 0
        self.previous = None
        self.uptime_decreases = 0
        self.sequence_repeats = 0
        self.sequence_gaps = 0
        self.channels = {name: {'samples': 0, 'valid_samples': 0,
                               'sentinel_minus_one': 0, 'invalid_samples': 0,
                               'last_mm': None, 'min_valid_mm': None,
                               'max_valid_mm': None} for name in CHANNELS}

    def accept_hello(self, frame):
        # Caller has validated checksum. Unknown layouts remain UNKNOWN.
        fields = frame.fields
        if (frame.frame_type != 'HELLO' or len(fields) < 3
                or len(fields[2]) != 3 or any(c not in '01' for c in fields[2])):
            self.hello_error = 'UNKNOWN_HELLO_LAYOUT'
            self.hello = None
            self.hello_seen = None
            return
        self.hello_seen = self.clock()
        self.hello_error = None
        self.previous = None  # A boot HELLO starts a new telemetry identity epoch.
        self.hello = {'firmware_name': fields[0], 'revision': fields[1],
                      'feature_digits': fields[2],
                      'ultrasonic_enabled_at_boot': fields[2][2] == '1',
                      'raw_fields': list(fields),
                      'source': 'checksummed ESP32 HELLO; not disk source',
                      'pinout_verified': False, 'binary_identity_verified': False}

    def accept_telemetry(self, telemetry):
        if self.previous:
            seq, uptime = self.previous
            if telemetry.uptime_ms < uptime:
                self.uptime_decreases += 1  # Reset OR uint32 wrap; not proof of reboot.
                # A previous boot's HELLO must not describe a new telemetry epoch.
                self.hello = None
                self.hello_seen = None
                self.hello_error = 'UPTIME_DECREASE: need new HELLO identity'
            else:
                step = (telemetry.sequence - seq) & 0xffff
                self.sequence_repeats += int(step == 0)
                if step != 1:
                    self.sequence_gaps += 1  # Count discontinuous pairs, not inferred loss.
        self.previous = (telemetry.sequence, telemetry.uptime_ms)
        self.telemetry_seen = self.clock()
        self.telemetry_count += 1
        values = (telemetry.ultrasonic_left_mm, telemetry.ultrasonic_center_mm,
                  telemetry.ultrasonic_right_mm)
        for name, raw in zip(CHANNELS, values):
            channel = self.channels[name]
            valid = math.isfinite(raw) and 0 < raw <= MAX_RANGE_M * 1000
            channel['samples'] += 1
            channel['valid_samples'] += int(valid)
            channel['invalid_samples'] += int(not valid)
            channel['sentinel_minus_one'] += int(raw == -1)
            channel['last_mm'] = raw if math.isfinite(raw) else None
            if valid:
                previous_min = channel['min_valid_mm']
                previous_max = channel['max_valid_mm']
                channel['min_valid_mm'] = raw if previous_min is None else min(previous_min, raw)
                channel['max_valid_mm'] = raw if previous_max is None else max(previous_max, raw)

    def snapshot(self):
        now = self.clock()
        age = None if self.telemetry_seen is None else max(0., now - self.telemetry_seen)
        fresh = age is not None and age <= STALE_SEC
        last = [c['last_mm'] for c in self.channels.values()]
        if not fresh:
            evidence = 'NO_CURRENT_TEL'
        elif self.hello and not self.hello['ultrasonic_enabled_at_boot']:
            evidence = 'ESP32_REPORTS_ULTRASONIC_DISABLED_AT_BOOT'
        elif all(value == -1 for value in last):
            evidence = 'ALL_CHANNELS_SENTINEL: disabled/timeout/invalid; cause not established'
        elif all(value is not None and 0 < value <= MAX_RANGE_M * 1000 for value in last):
            evidence = 'THREE_VALUES_RECEIVED: not measurement-age/commissioning proof'
        else:
            evidence = 'PARTIAL_OR_INVALID_CHANNELS'
        return {'firmware_hello': self.hello,
                'hello_age_sec': None if self.hello_seen is None else max(0., now - self.hello_seen),
                'hello_error': self.hello_error,
                'telemetry_samples': self.telemetry_count, 'tel_age_sec': age,
                'last_sequence': None if self.previous is None else self.previous[0],
                'last_uptime_ms': None if self.previous is None else self.previous[1],
                'uptime_decreases': self.uptime_decreases,
                'sequence_repeats': self.sequence_repeats,
                'sequence_discontinuous_pairs': self.sequence_gaps,
                'channels': {name: dict(value) for name, value in self.channels.items()},
                'evidence': evidence, 'raw_unit': 'mm',
                'measurement_age_verified': False,
                'motion_permission_changed': False}
