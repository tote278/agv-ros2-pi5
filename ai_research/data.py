"""Read bags offline. No rclpy/serial, no ROS publishers, no synthetic production data."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import numpy as np
from .common import BINS, SECTORS, MAX_RANGE, RISK_DISTANCE, save_json, sha256


class StandaloneMcap:
    """Official MCAP reader + rosbags CDR; original file stays read-only/unmodified."""
    def __init__(self,path):
        self.path=path

    def __enter__(self):
        from mcap.reader import make_reader
        from rosbags.typesys import get_typestore,Stores,get_types_from_msg
        from types import SimpleNamespace
        self.file=self.path.open('rb')
        self.reader=make_reader(self.file,validate_crcs=True)
        summary=self.reader.get_summary()
        if summary is None or summary.statistics is None:
            self.file.close()
            raise ValueError('Standalone MCAP needs a readable summary/statistics')
        self.store=get_typestore(Stores.ROS2_JAZZY)
        for schema in summary.schemas.values():
            if schema.encoding=='ros2msg':
                self.store.register(get_types_from_msg(schema.data.decode(),schema.name))
        self.connections=[]
        self.by_id={}
        for channel in summary.channels.values():
            if channel.message_encoding!='cdr':
                continue
            schema=summary.schemas[channel.schema_id]
            connection=SimpleNamespace(id=channel.id,topic=channel.topic,msgtype=schema.name,
                msgcount=summary.statistics.channel_message_counts.get(channel.id,0))
            self.connections.append(connection)
            self.by_id[channel.id]=connection
        self.start_time=summary.statistics.message_start_time
        self.end_time=summary.statistics.message_end_time
        return self

    def messages(self,connections):
        ids={c.id for c in connections}
        topics=[c.topic for c in connections]
        if not ids:
            return
        for _,channel,msg in self.reader.iter_messages(topics=topics,log_time_order=True):
            if channel.id in ids:
                yield self.by_id[channel.id],msg.log_time,msg.data

    def deserialize(self,raw,msgtype):
        return self.store.deserialize_cdr(raw,msgtype)

    def __exit__(self,*args):
        self.file.close()


def preprocess(ranges, angle_min, angle_increment, range_min, range_max, yaw=0.0):
    """Range/mask in body frame; +inf/NaN/no echo stays UNKNOWN, never CLEAR.

    Input extrinsic yaw must be explicitly supplied/verified for real scans.
    Each bin stores min valid distance; the second channel is valid-ray coverage.
    Labels: 1 geometric risk, 0 sufficiently observed distant sector, -1 unknown.
    """
    r = np.asarray(ranges, dtype=np.float64)
    if (r.ndim != 1 or len(r) < 12 or not all(math.isfinite(x) for x in
            (angle_min, angle_increment, range_min, range_max, yaw))
            or angle_increment == 0 or range_min < 0 or range_max <= range_min):
        raise ValueError('Invalid LaserScan metadata')
    a = angle_min + np.arange(len(r)) * angle_increment + yaw
    idx = np.floor(((a + math.pi) % (2 * math.pi)) / (2 * math.pi) * BINS).astype(int)
    valid = np.isfinite(r) & (r > 0) & (r >= range_min) & (r <= range_max)
    dist = np.full(BINS, MAX_RANGE, np.float64)
    np.minimum.at(dist, idx[valid], np.minimum(r[valid], MAX_RANGE))
    total = np.bincount(idx, minlength=BINS)
    count = np.bincount(idx[valid], minlength=BINS)
    coverage = np.divide(count, total, out=np.zeros(BINS), where=total > 0)
    x = np.stack([dist / MAX_RANGE, coverage]).astype(np.float32)
    sectors = dist.reshape(SECTORS, -1)
    masks = coverage.reshape(SECTORS, -1)
    known = masks.mean(1) >= 0.8
    risk = ((sectors < RISK_DISTANCE) & (masks > 0)).any(1)
    y = np.where(risk, 1, np.where(known, 0, -1)).astype(np.float32)
    return x, y, {'valid_fraction': float(valid.mean()), 'bin_coverage': float(coverage.mean()),
                  'unknown_sectors': int((y < 0).sum())}


def session_split(sessions, seed=42):
    unique = sorted(set(map(str, sessions)))
    if len(unique) < 3:
        raise ValueError('Need >=3 independent sessions; do NOT split adjacent frames')
    rng = np.random.default_rng(seed)
    rng.shuffle(unique)
    n = len(unique)
    ntest = max(1, n // 5)
    nval = max(1, n // 5)
    return {s: ('test' if i < ntest else 'validation' if i < ntest+nval else 'train')
            for i, s in enumerate(unique)}


def bag_paths(workspace):
    """No symlink traversal/venv scan. Metadata parents + loose MCAP, deduplicated."""
    import os
    dirs, loose = [], []
    for parent, names, files in os.walk(workspace, followlinks=False):
        names[:] = [n for n in names if n not in {'.venv', 'build', 'install', '.git', 'ai_research'}
                    and not (Path(parent)/n).is_symlink()]
        p = Path(parent)
        if 'metadata.yaml' in files:
            dirs.append(p)
        else:
            loose += [p/f for f in files if f.endswith(('.mcap', '.db3'))]
    return sorted(dirs + loose)


def laser_yaw(reader):
    """Read recorded static extrinsic; never blindly assign today's pi to old bags."""
    cs = [c for c in reader.connections if c.topic == '/tf_static']
    result = None
    for c, _, raw in reader.messages(connections=cs):
        msg = reader.deserialize(raw, c.msgtype)
        for t in msg.transforms:
            if t.header.frame_id.lstrip('/') == 'base_link' and t.child_frame_id.lstrip('/') == 'laser':
                q = t.transform.rotation
                # Planar only: tilted scans need full 3D projection, not silently ignored.
                if abs(q.x) > 1e-3 or abs(q.y) > 1e-3:
                    raise ValueError('Non-planar laser extrinsic needs explicit 3D preprocessing')
                value = math.atan2(2*q.w*q.z, 1-2*q.z*q.z)
                if result is not None and abs(math.atan2(math.sin(value-result), math.cos(value-result))) > 1e-3:
                    raise ValueError('Extrinsic changed during recording')
                result = value
    return result


def audit_and_convert(workspace, output, max_scans=1000):
    from rosbags.highlevel import AnyReader
    from rosbags.typesys import get_typestore, Stores
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    items, features, labels, sessions, times, contexts = [], [], [], [], [], []
    for path in bag_paths(workspace):
        sid = str(path.relative_to(workspace))
        record = {'session': sid, 'source': 'REAL_ROSBAG', 'status': 'READABLE',
                  'labels': 'WEAK_GEOMETRIC_LABEL_NOT_COLLISION_GROUND_TRUTH'}
        try:
            files = [path] if path.is_file() else sorted(path.glob('*.mcap')) + sorted(path.glob('*.db3'))
            record['sha256'] = {str(f.relative_to(workspace)): sha256(f) for f in files}
            reader_context=StandaloneMcap(path) if path.suffix=='.mcap' else AnyReader(
                [path], default_typestore=get_typestore(Stores.ROS2_JAZZY))
            with reader_context as reader:
                record['duration_sec'] = (reader.end_time-reader.start_time)/1e9
                record['topics'] = [{'name': c.topic, 'type': c.msgtype, 'count': c.msgcount}
                                    for c in reader.connections]
                names = {c.topic for c in reader.connections}
                scans = [c for c in reader.connections if c.topic == ('/scan' if '/scan' in names else '/scan_filtered')]
                record['laser_yaw_recorded_rad'] = laser_yaw(reader) if scans else None
                record['scan_source'] = scans[0].topic if scans else None
                relevant = scans + [c for c in reader.connections if c.topic in
                    {'/odom', '/imu/data_raw', '/ultrasonic_left', '/ultrasonic_center', '/ultrasonic_right'}]
                latest, state, stats = {}, Counter(), []
                last_stamp = None
                for c, stamp, raw in reader.messages(connections=relevant):
                    msg = reader.deserialize(raw, c.msgtype)
                    if c not in scans:
                        latest[c.topic] = (stamp, msg)
                        if c.topic.startswith('/ultrasonic'):
                            v = float(msg.data)
                            state['ultrasonic_valid_positive' if math.isfinite(v) and v > 0 else 'ultrasonic_invalid'] += 1
                        continue
                    state['scans_seen'] += 1
                    header_ns = msg.header.stamp.sec*10**9 + msg.header.stamp.nanosec
                    if last_stamp is not None and header_ns <= last_stamp:
                        state['scan_nonincreasing_stamp'] += 1
                    last_stamp = header_ns
                    stats.append(abs(stamp-header_ns)/1e9)
                    if state['scans_accepted'] >= max_scans:
                        continue
                    yaw = record['laser_yaw_recorded_rad']
                    if yaw is None or msg.header.frame_id.lstrip('/') != 'laser':
                        state['unverified_scan_frame_or_extrinsic'] += 1
                        continue
                    try:
                        x, y, quality = preprocess(msg.ranges, msg.angle_min, msg.angle_increment,
                                                   msg.range_min, msg.range_max, yaw)
                    except ValueError:
                        state['scan_bad_metadata'] += 1
                        continue
                    if quality['bin_coverage'] < 0.4 or header_ns <= 0 or abs(stamp-header_ns)/1e9 > 0.5:
                        state['scan_bad_quality_or_timestamp'] += 1
                        continue
                    ctx = {'session': sid, 'scan_stamp_ns': header_ns, 'bag_stamp_ns': stamp,
                           'quality': quality, 'laser_yaw_rad': yaw, 'source': 'REAL_ROSBAG',
                           'label_provenance': record['labels']}
                    for topic, (ts, m) in latest.items():
                        age = (stamp-ts)/1e9
                        if age < 0 or age > 0.2:
                            continue
                        if topic == '/odom':
                            ctx['odom'] = {'v': float(m.twist.twist.linear.x), 'w': float(m.twist.twist.angular.z),
                                           'x': float(m.pose.pose.position.x), 'y': float(m.pose.pose.position.y), 'age_sec': age}
                        elif topic == '/imu/data_raw':
                            ctx['imu_gyro_z'] = float(m.angular_velocity.z)
                        else:
                            # Legacy mm without measurement age/status is NOT trusted fusion/ground truth.
                            v = float(m.data)
                            ctx[topic] = {'raw_mm': v if math.isfinite(v) else None,
                                          'receive_age_sec': age, 'measurement_freshness': 'UNVERIFIED',
                                          'used_for_label': False}
                    features.append(x); labels.append(y); sessions.append(sid); times.append(header_ns); contexts.append(ctx)
                    state['scans_accepted'] += 1
                record['scan_quality_counts'] = dict(state)
                record['bag_header_skew_sec_p95'] = float(np.percentile(stats, 95)) if stats else None
        except Exception as e:
            record['status'] = 'ERROR'
            record['error'] = f'{type(e).__name__}: {e}'
        items.append(record)
    np.savez_compressed(out/'real_scans.npz', x=np.asarray(features, np.float32).reshape(-1,2,BINS),
                        y=np.asarray(labels,np.float32).reshape(-1,SECTORS),
                        sessions=np.asarray(sessions,str), timestamps_ns=np.asarray(times,np.int64),
                        source=np.array('REAL_ROSBAG_WEAK_LABEL'))
    save_json(out/'scan_context.json', contexts)
    summary = {'bags': items, 'real_scan_samples': len(features), 'real_scan_sessions': len(set(sessions)),
               'physical_ground_truth': False, 'provenance': 'REAL_ROSBAG_WITH_WEAK_GEOMETRIC_LABEL',
               'independent_session_split_possible': len(set(sessions)) >= 3,
               'scan_limit_per_session': max_scans,
               'limitations': ['No human collision/obstacle labels', 'Legacy ultrasonic measurement age unverified; excluded from labels',
                               'Old recordings have historical extrinsics; not evidence of current runtime',
                               'Scan sessions <3: no honest real train/validation/test split', 'TF/goal/feedback availability listed, not fused for risk labels']}
    save_json(out/'dataset_audit.json', summary)
    print(json.dumps({'bags': len(items), 'samples': len(features), 'scan_sessions': len(set(sessions)),
                      'reader_errors': [b['session'] for b in items if b['status']=='ERROR']}))
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--workspace', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--max-scans', type=int, default=1000)
    a = p.parse_args()
    if a.max_scans < 1:
        p.error('max-scans must be positive')
    audit_and_convert(a.workspace, a.output, a.max_scans)
