"""Readiness and fallback only. No control authority under any state."""
from collections import deque
from .sensors import finite


def disagreement(rl, nav, now, max_age=.5):
    empty = {'valid': False, 'reason': 'NO_COMPARABLE_FRESH_NAV2_AND_RL',
             'delta_linear_m_s': None, 'delta_angular_rad_s': None}
    if not rl or not nav or not rl.get('valid') or nav.get('valid') is False or rl.get('frame') != 'base_link' or nav.get('frame') != 'base_link':
        return empty
    if not all(finite(x) for x in (rl.get('received_mono'), nav.get('received_mono'), now)):
        return empty
    if not all(0 <= now-x <= max_age for x in (rl['received_mono'], nav['received_mono'])): return empty
    proposal = rl.get('output', [])
    if len(proposal) != 2 or not all(finite(x) for x in (*proposal, nav.get('linear'), nav.get('angular'))): return empty
    return {'valid': True, 'reason': '', 'delta_linear_m_s': proposal[0]-nav['linear'],
            'delta_angular_rad_s': proposal[1]-nav['angular']}


class Supervisor:
    def __init__(self, required_sensors=('scan', 'odom'), required_models=('dl', 'rl'),
                 max_result_age=.5, history_limit=300):
        self.required_sensors, self.required_models = required_sensors, required_models
        self.max_age = max_result_age
        self.history, self.events = deque(maxlen=history_limit), deque(maxlen=100)
        self.state = 'INITIALIZING'

    def evaluate(self, sensors, tf_valid, models, now, synced=True, geometry=None, nav=None):
        missing = [n for n in self.required_sensors if not sensors.get(n, {}).get('valid')]
        safe_models = {}
        for name in self.required_models:
            result = dict(models.get(name, {'valid': False, 'state': 'MODEL_BLOCKED',
                                            'reason': 'NO_COMPATIBLE_PRETRAINED_MANIFEST'}))
            timestamp = result.get('received_mono')
            input_timestamp = result.get('input_received_mono', timestamp)
            if result.get('valid') and (not finite(timestamp) or not finite(input_timestamp)
                    or not 0 <= now-timestamp <= self.max_age or not 0 <= now-input_timestamp <= self.max_age):
                result.update(valid=False, state='STALE', reason='INFERENCE_RESULT_EXPIRED', output=None)
            safe_models[name] = result
        if missing: state, reasons = 'WAITING_FOR_SENSORS', [f'{n}: {sensors.get(n, {}).get("state", "ABSENT")}' for n in missing]
        elif not tf_valid: state, reasons = 'WAITING_FOR_TF', ['SCAN_EXTRINSIC_AT_TIMESTAMP_UNAVAILABLE']
        elif not synced: state, reasons = 'DEGRADED', ['TEMPORAL_WINDOW_EXCEEDED']
        elif any(m.get('state') == 'MODEL_BLOCKED' for m in safe_models.values()):
            state, reasons = 'MODEL_BLOCKED', [f'{k}: {v.get("reason", "")}' for k,v in safe_models.items() if not v.get('valid')]
        elif not all(m.get('valid') for m in safe_models.values()):
            state, reasons = 'DEGRADED', [f'{k}: {v.get("reason", "NOT_READY")}' for k,v in safe_models.items() if not v.get('valid')]
        else: state, reasons = 'READY_SHADOW', []
        if state != 'READY_SHADOW':
            for result in safe_models.values():
                result.update(runtime_valid=bool(result.get('valid')), valid=False, output=None)
        if state != self.state:
            self.events.append({'monotonic': now, 'from': self.state, 'to': state, 'reasons': reasons})
        self.state = state
        snapshot = {'state': state, 'reasons': reasons, 'sensors': sensors, 'tf_valid': tf_valid,
                    'models': safe_models, 'geometry': geometry, 'motion_permission': False,
                    'fallback': 'AI_RESULTS_WITHHELD_NAV2_UNCHANGED' if state != 'READY_SHADOW' else 'NONE_SHADOW_ONLY',
                    'disagreement': disagreement(safe_models.get('rl'), nav, now),
                    'events': list(self.events)}
        self.history.append({'monotonic': now, 'state': state})
        return snapshot
