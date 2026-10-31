#!/usr/bin/env python3
"""Bounded, offline JSON commissioning evidence review. No live robot access.

Usage: python3 tools/ultrasonic_commissioning_check.py --template
       python3 tools/ultrasonic_commissioning_check.py evidence.json --root DIR

Schema v1 is demonstrated by template(). Replace UNVERIFIED/null fields only
with recorded evidence; never populate it from a simulation or technical smoke.
All artifact paths are relative regular files below DIR (default: input parent).
Each artifact declares SHA256, LIVE_RECORDED_PHYSICAL provenance and the current
session/boot. Firmware needs current-boot application readback matching the
approved image hash, plus boot HELLO111. Disk source and HELLO alone are not
binary proof. All three mounts need measured XYZ/yaw/pitch/FOV and manual beam
coverage evidence. Each channel requires critical/early_stop/invalid/timeout/
stale/recovery/new_ack records, retaining nulls, latch and explicit new-ACK policy.
new_ack records prove a required explicit ACK, not permission to send one.
Reboot proof must invalidate commissioning and revalidate firmware/hardware.
Runtime needs >=3 ordered snapshots, all fresh, >=22cm and stopped/uncommissioned.

GO_FOR_OPERATOR_REVIEW means only that declared evidence is internally consistent
and recent (30 minutes). SHA256 cannot authenticate physical truth or an operator
statement. A reviewer must inspect the recordings and actual boot/hardware.
This program NEVER sets hardware_verified, ARM or motion, and never writes files,
opens serial, imports ROS, starts processes or invokes executables.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat

MAX_JSON_BYTES = 1024 * 1024
MAX_ARTIFACT_BYTES = 2 * 1024 * 1024
MAX_TOTAL_ARTIFACT_BYTES = 16 * 1024 * 1024
CHANNELS = ('left', 'center', 'right')
CASES = ('critical', 'early_stop', 'invalid', 'timeout', 'stale', 'recovery', 'new_ack')
PHYSICAL = 'LIVE_RECORDED_PHYSICAL'
SHA = re.compile(r'^[0-9a-f]{64}$')


def _number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _text(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 256


def _object(value):
    return value if isinstance(value, dict) else {}


def _report(errors):
    return {'decision': 'NO_GO' if errors else 'GO_FOR_OPERATOR_REVIEW',
            'errors': errors,
            'grants': {'hardware_verified': False, 'arm': False, 'motion': False},
            'limitations': 'Declared provenance and file hashes do not establish authenticity '
                           'of physical recordings or operator statements. Manual review of '
                           'current boot, firmware and hardware remains mandatory; no motion grant.'}


def _read_regular(path, limit):
    # NONBLOCK prevents a replaced path/FIFO from blocking; fstat checks the opened file.
    flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError('not a bounded regular file')
        content = stream.read(limit + 1)
        if len(content) > limit:
            raise ValueError('file exceeds size limit')
        return content


def load_json(path):
    def pairs(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValueError('duplicate JSON key: ' + key)
            obj[key] = value
        return obj

    def nonfinite(value):
        raise ValueError('non-finite JSON number: ' + value)

    try:
        return json.loads(_read_regular(path, MAX_JSON_BYTES),
                          object_pairs_hook=pairs, parse_constant=nonfinite)
    except (UnicodeError, RecursionError) as error:
        raise ValueError('invalid or excessively nested JSON') from error


def template():
    mount = {'xyz_m': [None, None, None], 'yaw_rad': None, 'pitch_rad': None,
             'field_of_view_rad': None, 'measured': False,
             'coverage_validated': False, 'artifact': 'UNVERIFIED'}
    case = {'artifact': 'UNVERIFIED', 'observed_at': None,
            'distance_m': None, 'source_state': 'UNVERIFIED',
            'guard_state': 'UNVERIFIED', 'age_sec': None, 'blocked': True,
            'latched': True, 'auto_resume': False, 'new_ack_required': True}
    return {'schema_version': 1, 'provenance': 'UNVERIFIED',
            'session': {'id': 'UNVERIFIED', 'boot_id': 'UNVERIFIED',
                        'robot_id': 'UNVERIFIED', 'captured_at': None},
            'operator': {'name': None, 'approved': False,
                         'approved_at': None, 'scope': 'REVIEW_ONLY'},
            'artifacts': {'UNVERIFIED': {'path': None, 'sha256': None,
                          'provenance': 'UNVERIFIED', 'session_id': 'UNVERIFIED',
                          'boot_id': 'UNVERIFIED'}},
            'firmware': {'binary_sha256': None, 'boot_id': 'UNVERIFIED',
                         'proof_kind': 'UNVERIFIED', 'image_artifact': 'UNVERIFIED',
                         'readback_artifact': 'UNVERIFIED',
                         'hello': {'features': None, 'artifact': 'UNVERIFIED'}},
            'hardware': {'identity': 'UNVERIFIED', 'operator_confirmed': False,
                         'artifact': 'UNVERIFIED',
                         'mounting': {c: dict(mount, xyz_m=list(mount['xyz_m'])) for c in CHANNELS}},
            'fault_matrix': {c: {name: dict(case) for name in CASES} for c in CHANNELS},
            'reboot_validation': {'previous_boot_id': None, 'boot_id': 'UNVERIFIED',
                                  'artifact': 'UNVERIFIED',
                                  'commissioning_invalidated': False,
                                  'firmware_revalidated': False,
                                  'hardware_revalidated': False, 'auto_resume': False},
            'runtime': {'artifact': 'UNVERIFIED', 'boot_id': 'UNVERIFIED', 'records': []}}


def analyze(document, evidence_root, now=None):
    errors = []

    def need(condition, code):
        if not condition:
            errors.append(code)

    now = datetime.now(timezone.utc) if now is None else now
    if not isinstance(now, datetime) or now.tzinfo is None:
        return _report(['REVIEW_TIME_REQUIRES_TIMEZONE'])
    if not isinstance(document, dict):
        return _report(['SCHEMA_ROOT_NOT_OBJECT'])
    need(type(document.get('schema_version')) is int and document['schema_version'] == 1,
         'SCHEMA_VERSION_REQUIRED_1')
    need(document.get('provenance') == PHYSICAL, 'PHYSICAL_PROVENANCE_REQUIRED')
    session = _object(document.get('session'))
    for key in ('id', 'boot_id', 'robot_id'):
        need(_text(session.get(key)) and session[key] != 'UNVERIFIED', 'SESSION_' + key.upper())

    def timestamp(value, label):
        try:
            if not isinstance(value, str) or len(value) > 64:
                raise ValueError()
            parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
            if parsed.tzinfo is None or not -5 <= (now-parsed).total_seconds() <= 1800:
                raise ValueError()
        except (ValueError, TypeError, OverflowError):
            errors.append(label + '_TIME_INVALID_OR_NOT_RECENT')

    timestamp(session.get('captured_at'), 'SESSION')
    operator = _object(document.get('operator'))
    need(operator.get('approved') is True and _text(operator.get('name'))
         and operator.get('scope') == 'REVIEW_ONLY', 'OPERATOR_EXPLICIT_NAMED_REVIEW_APPROVAL_REQUIRED')
    timestamp(operator.get('approved_at'), 'OPERATOR_APPROVAL')

    artifacts = _object(document.get('artifacts'))
    valid_artifacts = {}
    need(0 < len(artifacts) <= 32, 'ARTIFACT_COUNT_1_TO_32_REQUIRED')
    root = Path(evidence_root).resolve()
    total = 0
    for identifier, raw in list(artifacts.items())[:32]:
        item = _object(raw)
        label = 'ARTIFACT_' + str(identifier)[:80]
        need(item.get('provenance') == PHYSICAL, label + '_PHYSICAL_PROVENANCE')
        need(item.get('session_id') == session.get('id') and item.get('boot_id') == session.get('boot_id'),
             label + '_SESSION_BOOT_MISMATCH')
        expected = item.get('sha256')
        if not isinstance(expected, str) or not SHA.fullmatch(expected):
            errors.append(label + '_SHA256_INVALID')
            continue
        try:
            relative = item.get('path')
            if not _text(relative) or Path(relative).is_absolute() or '..' in Path(relative).parts:
                raise ValueError('relative path required')
            path = root / relative
            if any(part.is_symlink() for part in [path, *path.parents] if part != root):
                raise ValueError('symlinks forbidden')
            if not path.resolve().is_relative_to(root):
                raise ValueError('path outside evidence root')
            content = _read_regular(path, min(MAX_ARTIFACT_BYTES, MAX_TOTAL_ARTIFACT_BYTES-total))
            total += len(content)
            if total > MAX_TOTAL_ARTIFACT_BYTES:
                raise ValueError('total evidence bytes exceeded')
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError('artifact SHA256 mismatch')
            valid_artifacts[identifier] = expected
        except (OSError, ValueError, RuntimeError):
            errors.append(label + '_FILE_INVALID_MISSING_OVERSIZE_OR_HASH_MISMATCH')

    def reference(value, label):
        need(isinstance(value, str) and value in valid_artifacts, label + '_EVIDENCE_ARTIFACT_REQUIRED')

    firmware = _object(document.get('firmware'))
    need(firmware.get('boot_id') == session.get('boot_id'), 'FIRMWARE_BOOT_MISMATCH')
    need(firmware.get('proof_kind') == 'CURRENT_BOOT_READBACK_MATCH', 'FIRMWARE_CURRENT_BOOT_BINARY_PROOF_REQUIRED')
    binary = firmware.get('binary_sha256')
    need(isinstance(binary, str) and bool(SHA.fullmatch(binary)), 'FIRMWARE_BINARY_SHA256_REQUIRED')
    for key in ('image_artifact', 'readback_artifact'):
        ref = firmware.get(key)
        reference(ref, 'FIRMWARE_' + key.upper())
        need(isinstance(ref, str) and valid_artifacts.get(ref) == binary,
             'FIRMWARE_' + key.upper() + '_BINARY_HASH_MISMATCH')
    image = firmware.get('image_artifact'); readback = firmware.get('readback_artifact')
    image_path = _object(artifacts.get(image)).get('path') if isinstance(image, str) else None
    readback_path = _object(artifacts.get(readback)).get('path') if isinstance(readback, str) else None
    need(isinstance(image_path, str) and isinstance(readback_path, str)
         and image != readback and image_path != readback_path,
         'FIRMWARE_READBACK_MUST_BE_SEPARATE_FROM_DISK_IMAGE')
    hello = _object(firmware.get('hello'))
    need(hello.get('features') == '111', 'CURRENT_BOOT_HELLO111_REQUIRED')
    reference(hello.get('artifact'), 'HELLO')

    hardware = _object(document.get('hardware'))
    need(hardware.get('identity') == session.get('robot_id') and hardware.get('operator_confirmed') is True,
         'HARDWARE_OPERATOR_IDENTITY_PROOF_REQUIRED')
    reference(hardware.get('artifact'), 'HARDWARE')
    mounting = _object(hardware.get('mounting'))
    for channel in CHANNELS:
        item = _object(mounting.get(channel)); label = 'MOUNT_' + channel.upper()
        xyz = item.get('xyz_m')
        need(isinstance(xyz, list) and len(xyz) == 3
             and all(_number(x) and abs(x) <= 5 for x in xyz), label + '_XYZ_REQUIRED')
        for key, bound in (('yaw_rad', math.pi), ('pitch_rad', math.pi/2)):
            v = item.get(key)
            need(_number(v) and abs(v) <= bound, label + '_' + key.upper())
        fov = item.get('field_of_view_rad')
        need(_number(fov) and 0 < fov <= math.pi, label + '_FOV_REQUIRED')
        need(item.get('measured') is True and item.get('coverage_validated') is True,
             label + '_MEASURED_COVERAGE_REQUIRED')
        reference(item.get('artifact'), label)

    matrix = _object(document.get('fault_matrix'))
    for channel in CHANNELS:
        rows = _object(matrix.get(channel))
        for name in CASES:
            item = _object(rows.get(name)); label = 'FAULT_' + channel.upper() + '_' + name.upper()
            reference(item.get('artifact'), label)
            timestamp(item.get('observed_at'), label)
            d, age = item.get('distance_m'), item.get('age_sec')
            source, guard = item.get('source_state'), item.get('guard_state')
            valid = _number(age) and age >= 0
            if name in ('critical', 'early_stop', 'recovery', 'new_ack'):
                valid = valid and _number(d) and source == 'VALID' and age <= .5
                if name == 'critical': valid = valid and 0 < d < .05 and guard == 'DANGER'
                elif name == 'early_stop': valid = valid and .05 <= d < .2 and guard == 'CAUTION'
                else: valid = valid and .22 <= d <= 4.2875 and guard == 'VALID'
            elif name in ('invalid', 'timeout'):
                valid = valid and d is None and guard == 'INVALID' and source == name.upper() and age <= .5
            else:
                valid = valid and d is None and guard == 'STALE' and source in ('VALID', 'STALE') and age > .5
            need(valid, label + '_DISTANCE_STATUS_AGE_CONTRADICTION')
            need(item.get('blocked') is True and item.get('latched') is True
                 and item.get('auto_resume') is False and item.get('new_ack_required') is True,
                 label + '_LATCH_NEW_ACK_NO_AUTO_RESUME_REQUIRED')

    reboot = _object(document.get('reboot_validation'))
    need(_text(reboot.get('previous_boot_id')) and reboot['previous_boot_id'] != session.get('boot_id')
         and reboot.get('boot_id') == session.get('boot_id'), 'REBOOT_NEW_BOOT_ID_REQUIRED')
    need(all(reboot.get(k) is True for k in ('commissioning_invalidated', 'firmware_revalidated', 'hardware_revalidated'))
         and reboot.get('auto_resume') is False, 'REBOOT_INVALIDATION_REVALIDATION_NO_RESUME_REQUIRED')
    reference(reboot.get('artifact'), 'REBOOT')

    runtime = _object(document.get('runtime'))
    reference(runtime.get('artifact'), 'RUNTIME')
    need(runtime.get('boot_id') == session.get('boot_id'), 'RUNTIME_BOOT_MISMATCH')
    rows = runtime.get('records')
    if not isinstance(rows, list) or not 3 <= len(rows) <= 120:
        errors.append('RUNTIME_3_TO_120_SNAPSHOTS_REQUIRED')
        rows = []
    previous = None
    relative_lag = 0.
    for index, raw in enumerate(rows):
        row = _object(raw); label = 'RUNTIME_' + str(index)
        seq, uptime, received = (row.get(k) for k in ('measurement_sequence', 'esp32_uptime_ms', 'received_mono'))
        identity_valid = (type(seq) is int and 0 <= seq <= 65535
                          and type(uptime) is int and 0 <= uptime <= 0xffffffff
                          and _number(received) and received >= 0)
        need(identity_valid, label + '_SOURCE_IDENTITY_REQUIRED')
        if identity_valid and previous is not None:
            old_seq, old_uptime, old_received = previous
            need(0 < (seq-old_seq) & 0xffff < 0x8000
                 and 0 < (uptime-old_uptime) & 0xffffffff < 0x80000000
                 and received > old_received, label + '_DUPLICATE_REORDER_RESET')
            device_dt = ((uptime-old_uptime) & 0xffffffff)/1000.
            relative_lag = max(0., relative_lag + max(0., received-old_received)-device_dt)
        if identity_valid:
            previous = (seq, uptime, received)
        need(row.get('measurement_age_verified') is True and row.get('hardware_verified') is False
             and row.get('blocked') is True and row.get('latched') is True and row.get('armed') is False,
             label + '_STOPPED_UNCOMMISSIONED_STATE_REQUIRED')
        channels = _object(row.get('channels'))
        for channel in CHANNELS:
            c = _object(channels.get(channel)); d = c.get('distance_m'); age = c.get('age_sec')
            need(c.get('source_state') == 'VALID' and c.get('state') == 'VALID'
                 and _number(d) and .22 <= d <= 4.2875
                 and _number(age) and 0 <= age and age+relative_lag <= .5,
                 label + '_' + channel.upper() + '_NOT_FRESH_CLEAR_FOR_REVIEW')
    return _report(errors)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', nargs='?')
    parser.add_argument('--root', type=Path)
    parser.add_argument('--template', action='store_true')
    args = parser.parse_args(argv)
    if args.template:
        print(json.dumps(template(), indent=2, allow_nan=False))
        return 0
    if not args.input:
        print(json.dumps(_report(['INPUT_JSON_REQUIRED'])))
        return 2
    path = Path(args.input)
    try:
        result = analyze(load_json(path), args.root or path.parent)
    except (OSError, ValueError, RuntimeError, TypeError, RecursionError) as error:
        result = _report(['INPUT_INVALID: ' + str(error)[:200]])
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['decision'] == 'GO_FOR_OPERATOR_REVIEW' else 2


if __name__ == '__main__':
    raise SystemExit(main())
