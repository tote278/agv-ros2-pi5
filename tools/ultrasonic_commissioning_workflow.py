#!/usr/bin/env python3
"""Versioned OFFLINE review state machine. Never imports ROS or opens serial.

This prepares activation policy for review; it is deliberately not connected to
Bridge.hardware_verified, ARM, acknowledge or motion. Every receipt grants false.
Declared identity/physical provenance require manual operator verification.
"""
import argparse
from collections import deque
import copy
import hashlib
import json
import math
import re
import time

from ultrasonic_commissioning_check import analyze, template

VERSION = 1
SHA = re.compile(r'^[0-9a-f]{64}$')
IDENTITY_KEYS = ('host_boot_id', 'esp_boot_id', 'firmware_sha256',
                 'hardware_sha256', 'source_sha256')
ACTIVE = ('EVIDENCE_READY', 'REVIEW_APPROVED')


def number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def valid_identity(identity):
    if not isinstance(identity, dict) or set(identity) != set(IDENTITY_KEYS):
        return False
    return all(isinstance(identity[k], str) and 0 < len(identity[k]) <= 128
               and identity[k] != 'UNVERIFIED' for k in IDENTITY_KEYS[:2]) and all(
        isinstance(identity[k], str) and SHA.fullmatch(identity[k]) for k in IDENTITY_KEYS[2:])


class CommissioningReview:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.state = 'PENDING'
        self.reason = 'No current-boot reviewed evidence'
        self.identity = None
        self.evidence_sha256 = None
        self.operator = None
        self.expires_at = None
        self.clear_since = None
        self.health_at = None
        self.measurement = None
        self.transport_delay = 0.
        self.fresh_until = None
        self.last_now = None
        self.audit = deque(maxlen=64)
        self.revision = 0

    def _transition(self, state, reason, now):
        self.state, self.reason = state, reason[:160]
        self.revision += 1
        self.audit.append({'revision': self.revision, 'state': state,
                           'reason': self.reason, 'at_mono': now})
        if state not in ACTIVE:
            self.operator = None
            self.health_at = self.clear_since = self.measurement = None
            self.transport_delay = 0.
            self.fresh_until = None

    def _now(self):
        now = self.clock()
        if not number(now) or now < 0 or self.last_now is not None and now < self.last_now:
            self._transition('REVOKED', 'Invalid/backward monotonic clock', self.last_now)
            return None
        self.last_now = now
        if self.state in ACTIVE and now >= self.expires_at:
            self._transition('EXPIRED', 'Evidence review TTL elapsed', now)
        return now

    def status(self):
        now = self._now()
        if (now is not None and self.state in ACTIVE and self.health_at is not None
                and now > self.fresh_until):
            self._transition('REVOKED', 'Stationary sensor health expired', now)
        return {'version': VERSION, 'state': self.state, 'reason': self.reason,
                'revision': self.revision, 'identity': copy.deepcopy(self.identity),
                'evidence_sha256': self.evidence_sha256, 'operator': self.operator,
                'grants': {'hardware_verified': False, 'arm': False, 'motion': False},
                'runtime_activation_connected': False, 'audit': copy.deepcopy(list(self.audit))}

    def submit(self, document, root, current_identity, *, now_utc=None):
        now = self._now()
        if now is None:
            return self.status()
        self.operator = None
        self.identity = self.evidence_sha256 = None
        self.clear_since = self.health_at = self.measurement = None
        self.transport_delay = 0.
        self.fresh_until = None
        try:
            report = analyze(document, root, now=now_utc)
            binding = document.get('workflow_binding', {})
            session = document.get('session', {})
            firmware = document.get('firmware', {})
            valid = (valid_identity(current_identity)
                     and type(binding.get('version')) is int and binding['version'] == VERSION
                     and binding.get('identity') == current_identity
                     and session.get('boot_id') == current_identity['esp_boot_id']
                     and firmware.get('binary_sha256') == current_identity['firmware_sha256']
                     and report['decision'] == 'GO_FOR_OPERATOR_REVIEW'
                     and not report['errors'] and not any(report['grants'].values()))
            raw = json.dumps(document, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
            valid = valid and len(raw) <= 1024*1024
        except (ValueError, TypeError, KeyError, AttributeError, OSError, OverflowError, RecursionError):
            valid = False
        if not valid:
            self._transition('EVIDENCE_REJECTED', 'Invalid evidence/current-boot binding', now)
        else:
            self.identity = copy.deepcopy(current_identity)
            self.evidence_sha256 = hashlib.sha256(raw).hexdigest()
            self.expires_at = now+1800.
            self._transition('EVIDENCE_READY', 'Manual approval and fresh stationary window required', now)
        return self.status()

    def observe(self, status, current_identity, *, stopped, armed):
        now = self._now()
        if now is None or self.state not in ACTIVE:
            return False
        valid = (current_identity == self.identity and stopped is True and armed is False
                 and (self.health_at is None or now <= self.fresh_until))
        try:
            valid = valid and all(status[k] is value for k, value in (
                ('hardware_verified', False), ('blocked', True), ('latched', True),
                ('measurement_age_verified', True)))
            seq, uptime = status['measurement_sequence'], status['esp32_uptime_ms']
            valid = valid and type(seq) is int and 0 <= seq <= 65535 and type(uptime) is int and 0 <= uptime <= 0xffffffff
            if self.measurement is not None:
                old_seq, old_uptime = self.measurement
                valid = valid and 0 < (seq-old_seq)&0xffff < 0x8000 and 0 < (uptime-old_uptime)&0xffffffff < 0x80000000
                self.transport_delay = max(0., self.transport_delay
                    + now-self.health_at-((uptime-old_uptime)&0xffffffff)/1000.)
            budget = .5
            for channel in ('left', 'center', 'right'):
                c = status['channels'][channel]
                valid = (valid and c['state'] == c['source_state'] == 'VALID'
                         and number(c['distance_m']) and .22 <= c['distance_m'] <= 4.2875
                         and number(c['age_sec']) and 0 <= c['age_sec']
                         and c['age_sec']+self.transport_delay <= .5)
                if valid:
                    budget = min(budget, .5-c['age_sec']-self.transport_delay)
        except (KeyError, TypeError, ValueError, OverflowError):
            valid = False
        if not valid:
            self._transition('REVOKED', 'Identity/order/sensor/stationary safety lost', now)
            return False
        self.health_at = now
        self.fresh_until = now+budget
        self.clear_since = now if self.clear_since is None else self.clear_since
        self.measurement = (seq, uptime)
        return True

    def approve(self, operator, evidence_sha256, *, scope):
        now = self._now()
        if (now is not None and self.state in ACTIVE and scope == 'COMMISSIONING_REVIEW_ONLY'
                and isinstance(operator, str) and 0 < len(operator.strip()) <= 80
                and evidence_sha256 == self.evidence_sha256
                and self.health_at is not None and now <= self.fresh_until
                and self.clear_since is not None and now-self.clear_since >= 1.):
            self.operator = operator.strip()
            self._transition('REVIEW_APPROVED', 'Offline review only; runtime activation disconnected', now)
        else:
            self._transition('REVOKED', 'Approval identity/scope/digest/stable-health not satisfied', now)
        return self.status()

    def event(self, reason):
        now = self._now()
        self._transition('REVOKED', 'Event: '+str(reason)[:100], now)
        return self.status()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--template', action='store_true')
    args = parser.parse_args()
    output = template() if args.template else CommissioningReview().status()
    if args.template:
        output['workflow_binding'] = {'version': VERSION,
                                     'identity': {k: 'UNVERIFIED' for k in IDENTITY_KEYS}}
    print(json.dumps(output, indent=2, allow_nan=False))
