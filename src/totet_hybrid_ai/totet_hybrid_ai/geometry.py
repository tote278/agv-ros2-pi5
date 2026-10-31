"""Measured point geometry, never a learned model or a motion permission."""
import math
import numpy as np


def scan_features(ranges, angle_min, angle_increment, range_min, range_max, yaw, xy=(0., 0.)):
    values = (angle_min, angle_increment, range_min, range_max, yaw, *xy)
    if (yaw is None or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values)
            or not 0 < len(ranges) <= 8192 or not 0 < angle_increment <= math.pi
            or not 0 <= range_min < range_max or len(xy) != 2):
        raise ValueError('INVALID_SCAN_OR_EXTRINSIC')
    rr = np.asarray(ranges, dtype=np.float32)
    if rr.ndim != 1: raise ValueError('INVALID_SCAN_SHAPE')
    angles = angle_min + np.arange(len(rr), dtype=np.float32)*angle_increment + yaw
    valid = np.isfinite(rr) & (rr >= max(range_min, 1e-6)) & (rr <= range_max)
    points = np.column_stack((rr[valid]*np.cos(angles[valid])+xy[0],
                              rr[valid]*np.sin(angles[valid])+xy[1]))
    body_angles = np.arctan2(points[:, 1], points[:, 0])
    indices = (np.floor((body_angles+math.pi)/(2*math.pi)*144).astype(np.int32)) % 144
    bins = np.full(144, np.inf, dtype=np.float32)
    np.minimum.at(bins, indices, np.linalg.norm(points, axis=1))
    mask = np.isfinite(bins)
    features = np.zeros((2, 144), dtype=np.float32)
    features[0, mask] = np.minimum(bins[mask], 4.)/4.
    features[1] = mask
    return {'features': features, 'points': points, 'coverage': float(mask.mean()),
            'valid_beams': int(valid.sum()), 'invalid_beams': int((~valid).sum()),
            'schema': 'totet.scan.v1', 'frame': 'base_link'}


def geometry_risk(points, coverage):
    pp = np.asarray(points)
    if pp.ndim != 2 or pp.shape[1] != 2 or not np.isfinite(pp).all() or not math.isfinite(coverage):
        raise ValueError('INVALID_POINTS_OR_COVERAGE')
    # Same padded chassis extents, not a modification of Nav2 footprint.
    offset = np.maximum(np.abs(pp)-np.array([.09, .15]), 0.)
    distance = float(np.linalg.norm(offset, axis=1).min()) if len(pp) else None
    state = ('DANGER' if distance is not None and distance < .05 else
             'WARNING' if distance is not None and distance < .20 else
             'UNKNOWN' if coverage < .8 or distance is None else 'LOW_OBSERVED_RISK')
    return {'state': state, 'min_clearance_m': distance, 'coverage': coverage,
            'provenance': 'ALGORITHMIC_BASELINE', 'confidence': None,
            'confidence_valid': False, 'motion_permission': False,
            'reason': 'Not a stopping-distance or collision-probability certificate'}
