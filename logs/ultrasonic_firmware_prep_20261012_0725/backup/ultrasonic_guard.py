"""Fail-closed ultrasonic policy; no ROS entities or steering commands.

Arrival freshness is not measurement freshness: current R1 TEL has no sonar
measurement timestamp. Firmware enablement/wiring must be verified separately.
"""
import math
import time

CHANNELS = ('left', 'center', 'right')  # Firmware logical names, NOT verified mounting.
CRITICAL_M = .05
EARLY_STOP_M = .20  # Provisional conservative STOP, not a validated braking curve.
RELEASE_M = .22
MAX_RANGE_M = 4.2875  # 25000 us timeout * .343 mm/us / 2.
STALE_SEC = .5


class UltrasonicGuard:
    def __init__(self, clock=time.monotonic, hardware_verified=False):
        self.clock = clock
        self.hardware_verified = hardware_verified
        self.samples = {}
        self.latched = True
        self.reason = 'STARTUP_LOCK: explicit ARM acknowledgement required'
        self.clear_since = None

    def update(self, values_mm):
        now = self.clock()
        previous = self.snapshot(now)
        clear = all(c['state']=='VALID' and c['distance_m']>=RELEASE_M
                    for c in previous['channels'].values())
        for name, raw in zip(CHANNELS, values_mm):
            valid = (isinstance(raw, (int, float)) and math.isfinite(raw)
                     and 0 < raw/1000 <= MAX_RANGE_M)
            self.samples[name] = {'distance_m':raw/1000 if valid else None,
                                  'received':now, 'valid':valid}
        current = self.snapshot(now)
        if current['hazard']:
            self.latched = True
            self.reason = current['hazard']
            self.clear_since = None
        elif all(c['distance_m']>=RELEASE_M for c in current['channels'].values()):
            if not clear or self.clear_since is None:
                self.clear_since = now
        else:
            self.clear_since = None

    def snapshot(self, now=None):
        now = self.clock() if now is None else now
        channels = {}
        for name in CHANNELS:
            s = self.samples.get(name)
            age = None if s is None else max(0., now-s['received'])
            distance = s['distance_m'] if s else None
            state = ('UNAVAILABLE' if s is None else 'STALE' if age>STALE_SEC
                     else 'INVALID' if not s['valid'] else 'DANGER' if distance<CRITICAL_M
                     else 'CAUTION' if distance<EARLY_STOP_M else 'VALID')
            channels[name] = {'distance_m':distance if state not in ('STALE','UNAVAILABLE','INVALID') else None,
                              'state':state, 'age_sec':age,
                              'mounting':'UNVERIFIED', 'unit':'m'}
        hazard = '; '.join(f'{name}:{c["state"]}' for name,c in channels.items()
                           if c['state']!='VALID')
        if not self.hardware_verified:
            hazard = 'HARDWARE_UNVERIFIED; '+hazard
        releasable = (not hazard and self.clear_since is not None
                      and now-self.clear_since>=1.
                      and all(c['distance_m']>=RELEASE_M for c in channels.values()))
        return {'channels':channels,'blocked':bool(hazard or self.latched),
                'latched':self.latched,'hazard':hazard,'reason':hazard or self.reason,
                'releasable':releasable,'critical_m':CRITICAL_M,'early_stop_m':EARLY_STOP_M,
                'release_m':RELEASE_M,'hardware_verified':self.hardware_verified,
                'measurement_age_verified':False}

    def allow_motion(self):
        s = self.snapshot()
        if s['hazard']:
            self.latched = True
            self.reason = s['hazard']
            self.clear_since = None
        return not self.latched and not s['hazard']

    def acknowledge(self):
        if not self.snapshot()['releasable']:
            return False
        self.latched = False
        self.reason = 'Explicit acknowledgement; no command sent'
        return True
