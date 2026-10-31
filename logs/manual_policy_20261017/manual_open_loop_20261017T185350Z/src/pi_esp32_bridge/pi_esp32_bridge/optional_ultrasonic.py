"""Optional sensor adapter; this module cannot grant motor permission."""
from dataclasses import replace
import math

OPTIONAL = 'OPTIONAL_TELEMETRY'
LEGACY = 'LEGACY_INTERLOCK'


def optional(node):
    return getattr(node, 'ultrasonic_role', LEGACY) == OPTIONAL


def optional_tel(frame):
    """After wire checksum validation, mark bad AUX numbers invalid, never clear.

    Core fields and strict protocol parser remain unchanged. -1 is the existing
    invalid diagnostic sentinel, not a distance or fabricated valid reading.
    """
    if frame.frame_type != 'TEL' or len(frame.fields) not in (10, 14):
        return frame
    fields = list(frame.fields)
    for index in (5, 6, 7):
        try:
            value = float(fields[index])
            # Jazzy Float32 setter uses this rounded bound (not FLT_MAX).
            good = math.isfinite(value) and abs(value) <= 3.402823466e38
        except (ValueError, TypeError, OverflowError):
            good = False
        if not good:
            fields[index] = '-1'
    return replace(frame, fields=tuple(fields))


def unavailable_snapshot():
    return {'blocked':True,'latched':True,'hardware_verified':False,
            'releasable':False,'measurement_age_verified':False,
            'reason':'OPTIONAL_TELEMETRY_UNAVAILABLE',
            'channels':{n:{'state':'UNAVAILABLE','source_state':'UNAVAILABLE',
                'distance_m':None,'age_sec':None} for n in ('left','center','right')}}
