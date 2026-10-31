"""Display adapter for legacy millimetre topics; never interprets invalid as clear."""
import math


def channels_from_telemetry(telemetry, guard=None, guard_age_sec=None):
    # Optional new firmware companion. Never keep live values from a stale RPC
    # merely because the legacy TEL topic is still arriving at 20Hz.
    if (isinstance(guard, dict) and guard.get('measurement_age_verified') is True
            and guard_valid(guard)):
        result = {}
        for channel, sample in guard['channels'].items():
            value = dict(sample)
            age = sample.get('age_sec')
            known_age = (isinstance(age,(int,float)) and math.isfinite(age) and age>=0
                         and isinstance(guard_age_sec,(int,float))
                         and math.isfinite(guard_age_sec) and guard_age_sec>=0)
            value['age_sec'] = age+guard_age_sec if known_age else None
            if (sample['state']=='UNAVAILABLE' and age is None
                    and isinstance(guard_age_sec,(int,float)) and 0<=guard_age_sec<=.5):
                value.update(state='UNAVAILABLE', distance_m=None)
            elif not known_age or guard_age_sec>.5 or value['age_sec']>.5:
                value.update(state='STALE', distance_m=None)
            result[channel] = value
        return result
    result = {}
    for channel in ('left','center','right'):
        sample = telemetry.get(f'ultrasonic_{channel}_mm', {})
        raw, age = sample.get('value'), sample.get('age_sec')
        valid = isinstance(raw,(float,int)) and math.isfinite(raw) and 0<raw<=4287.5
        state = ('UNAVAILABLE' if not sample else 'STALE' if not sample.get('available') or age is None or age>.5
                 else 'INVALID' if not valid else 'DANGER' if raw<50 else 'CAUTION' if raw<200 else 'VALID')
        result[channel] = {'distance_m':raw/1000 if state in ('VALID','CAUTION','DANGER') else None,
                           'state':state,'age_sec':age,'timestamp':sample.get('timestamp'),
                           'mounting':'UNVERIFIED','unit':'m'}
    return result


def guard_valid(value):
    if not isinstance(value,dict) or not isinstance(value.get('blocked'),bool) or not isinstance(value.get('releasable'),bool):
        return False
    channels=value.get('channels')
    if not isinstance(channels,dict) or set(channels)!= {'left','center','right'}:
        return False
    for c in channels.values():
        if not isinstance(c,dict) or c.get('state') not in ('VALID','CAUTION','DANGER','INVALID','STALE','UNAVAILABLE'):
            return False
        if c['state']=='VALID' and (not isinstance(c.get('distance_m'),(int,float))
                or not math.isfinite(c['distance_m']) or not .20<=c['distance_m']<=4.2875
                or not isinstance(c.get('age_sec'),(int,float)) or not 0<=c['age_sec']<=.5):
            return False
    if (not value['blocked'] or value['releasable']) and (value.get('hardware_verified') is not True or not all(c['state']=='VALID' for c in channels.values())):
        return False
    return True
