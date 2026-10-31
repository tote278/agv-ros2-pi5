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
        self.sensor_clear_since = None  # Diagnostic only, never used to grant motion.
        self.measurement_mode = False
        self.measurement_identity = None
        self.measurement_received = None
        self.transport_delay_sec = 0.

    def update_measurements(self, packet):
        """Checksummed UST only; never grants commissioning or acknowledges ARM."""
        received = self.clock()
        identity = self.measurement_identity
        if identity is not None:
            sequence, uptime = identity
            seq_step = (packet.sequence-sequence) & 0xffff
            time_step = (packet.uptime_ms-uptime) & 0xffffffff
            if not 0 < seq_step < 0x8000 or not 0 < time_step < 0x80000000:
                self.latched = True
                self.reason = 'UST_ORDER_INVALID: duplicate/reordered/reset packet'
                self.clear_since = self.sensor_clear_since = None
                return False
            # A buffered UART frame can arrive NOW with an old ESP32 uptime.
            # Retain host-vs-device elapsed lag across accepted frames; rapid
            # catch-up reduces it only as source uptime really advances.
            # The floor follows the earliest observed arrival phase, NOT an
            # absolute clock sync. Positive clock drift can conservatively
            # overestimate age; never silently reset lag after a receive gap.
            self.transport_delay_sec = max(0., self.transport_delay_sec
                + max(0., received-self.measurement_received)-time_step/1000.)
        self.measurement_mode = True
        self.measurement_identity = (packet.sequence, packet.uptime_ms)
        self.measurement_received = received
        self.update(packet.values_mm, packet.ages_ms, packet.states,
                    transport_delay_sec=self.transport_delay_sec)
        return True

    def update(self, values_mm, measurement_ages_ms=None, source_states=None,
               transport_delay_sec=0.):
        now = self.clock()
        previous = self.snapshot(now)
        clear = all(c['state']=='VALID' and c['distance_m']>=RELEASE_M
                    for c in previous['channels'].values())
        for index, (name, raw) in enumerate(zip(CHANNELS, values_mm)):
            valid = (isinstance(raw, (int, float)) and math.isfinite(raw)
                     and 0 < raw/1000 <= MAX_RANGE_M)
            source = None if source_states is None else source_states[index]
            valid = valid and (source is None or source == 'VALID')
            age = 0. if measurement_ages_ms is None else measurement_ages_ms[index]/1000
            self.samples[name] = {'distance_m':raw/1000 if valid else None,
                                  'received':now, 'valid':valid, 'source_state':source,
                                  'measurement_age_sec':age,
                                  'transport_delay_sec':transport_delay_sec,
                                  'sampled_uptime_ms':None if source is None or source=='UNAVAILABLE' else (
                                      self.measurement_identity[1]-measurement_ages_ms[index]) & 0xffffffff}
        current = self.snapshot(now)
        sensors_clear = all(c['state']=='VALID' and c['distance_m']>=RELEASE_M
                            for c in current['channels'].values())
        if sensors_clear:
            if not clear or self.sensor_clear_since is None:self.sensor_clear_since=now
        else:self.sensor_clear_since=None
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
            age = None if s is None or s['source_state']=='UNAVAILABLE' else (
                max(0., now-s['received'])+s['measurement_age_sec']+s['transport_delay_sec'])
            distance = s['distance_m'] if s else None
            state = ('UNAVAILABLE' if s is None or s['source_state']=='UNAVAILABLE' else 'STALE' if age>STALE_SEC
                     else 'STALE' if s['source_state']=='STALE'
                     else 'INVALID' if not s['valid'] else 'DANGER' if distance<CRITICAL_M
                     else 'CAUTION' if distance<EARLY_STOP_M else 'VALID')
            channels[name] = {'distance_m':distance if state not in ('STALE','UNAVAILABLE','INVALID') else None,
                              'state':state, 'age_sec':age,
                              'source_state':s['source_state'] if s else None,
                              'sampled_uptime_ms':s['sampled_uptime_ms'] if s else None,
                              'transport_delay_sec':s['transport_delay_sec'] if s else None,
                              'age_source':'ESP32 measurement + monotonic receive age + relative UART lag' if self.measurement_mode else 'TEL arrival only',
                              'mounting':'UNVERIFIED', 'unit':'m'}
        hazard = '; '.join(f'{name}:{c["state"]}' for name,c in channels.items()
                           if c['state']!='VALID')
        if not self.hardware_verified:
            hazard = 'HARDWARE_UNVERIFIED; '+hazard
        releasable = (not hazard and self.clear_since is not None
                      and now-self.clear_since>=1.
                      and all(c['distance_m']>=RELEASE_M for c in channels.values()))
        sensor_codes=[]
        for c in channels.values():
            code={'DANGER':'OBSTACLE','CAUTION':'OBSTACLE','INVALID':'SENSOR_INVALID',
                  'STALE':'STALE','UNAVAILABLE':'SENSOR_UNAVAILABLE'}.get(c['state'])
            if code and code not in sensor_codes:sensor_codes.append(code)
        release_distances=all(c['state']=='VALID' and c['distance_m']>=RELEASE_M for c in channels.values())
        measurement_ready=bool(self.measurement_mode and release_distances and self.sensor_clear_since is not None
                               and now-self.sensor_clear_since>=1.)
        codes=list(sensor_codes)
        if self.reason.startswith('UST_ORDER_INVALID'):codes.append('UST_ORDER_INVALID')
        if not self.measurement_mode:codes.append('MEASUREMENT_AGE_UNVERIFIED')
        if not self.hardware_verified:codes.append('COMMISSIONING_PENDING')
        if self.latched:codes.append('STOP_LATCHED')
        if not sensor_codes:
            if not release_distances:codes.append('RELEASE_DISTANCE_PENDING')
            elif not measurement_ready:codes.append('RELEASE_SETTLE_PENDING')
        return {'sensor_reason_codes':sensor_codes,'reason_codes':codes,
                'measurement_release_ready':measurement_ready,
                'channels':channels,'blocked':bool(hazard or self.latched),
                'latched':self.latched,'hazard':hazard,'reason':hazard or self.reason,
                'releasable':releasable,'critical_m':CRITICAL_M,'early_stop_m':EARLY_STOP_M,
                'release_m':RELEASE_M,'hardware_verified':self.hardware_verified,
                'measurement_age_verified':self.measurement_mode,
                'transport_delay_sec':self.transport_delay_sec,
                'measurement_sequence':None if self.measurement_identity is None else self.measurement_identity[0],
                'esp32_uptime_ms':None if self.measurement_identity is None else self.measurement_identity[1]}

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
