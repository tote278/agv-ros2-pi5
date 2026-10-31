"""Shared passive input client; no authority and no /cmd_vel publisher."""
import time
from .protocol import bounded, input_message
from .core import finite, LEASE


class LeaseInput:
    def __init__(self,source,emit,clock=time.monotonic,wall=time.time):
        self.source,self.emit,self.clock,self.wall=source,emit,clock,wall
        self.state={};self.seen=None;self.lease=None;self.sequence=0

    def update(self,raw):
        value=bounded(raw)
        if (not isinstance(value,dict) or value.get('version')!=1 or not finite(value.get('issued_at'))
                or not -.05<=self.wall()-value['issued_at']<=.3):
            self.state={};self.seen=None;return False
        self.state=value;self.seen=self.clock();return True

    def selected(self):
        lease=self.state.get('lease_id')
        return bool(self.seen is not None and 0<=self.clock()-self.seen<=.3
                    and self.state.get('phase')=='SELECTED' and self.state.get('active_source')==self.source
                    and isinstance(lease,str) and LEASE.fullmatch(lease))

    def send(self,linear,angular,issued_at=None):
        if not self.selected():return False
        if not finite(linear) or not finite(angular):return False
        limits=self.bounds()
        if not -limits['reverse_m_s']<=linear<=limits['linear_m_s'] or abs(angular)>limits['angular_rad_s']:return False
        if (linear or angular) and not (self.state.get('armed') is True and self.state.get('healthy') is True):return False
        lease=self.state['lease_id']
        if lease!=self.lease:self.lease,self.sequence=lease,0
        stamp=self.wall() if issued_at is None else issued_at
        if not finite(stamp) or not -.05<=self.wall()-stamp<=.25 or stamp<self.state.get('armed_at_unix',0.):return False
        self.sequence+=1
        self.emit(input_message(self.source,lease,self.sequence,linear,angular,stamp));return True

    def bounds(self):
        """Fresh status only; proposal cannot inherit the legacy client's .10 cap."""
        zero={'linear_m_s':0.,'reverse_m_s':0.,'angular_rad_s':0.}
        if not self.selected():return zero
        raw=self.state.get('command_limits');profile=self.state.get('command_profile')
        if profile in ('NAV2_EXISTING_V1','NAV2_020_V2'):
            expected={'linear_m_s':.20 if profile=='NAV2_020_V2' else .10,'reverse_m_s':.08,'angular_rad_s':.30}
            return expected if (self.source=='NAV2' and self.state.get('motion_authorized') is True and raw==expected) else zero
        if profile in ('WEB_MAPPING_010_V1','WEB_MAPPING_020_V1'):
            expected={'linear_m_s':.20 if profile=='WEB_MAPPING_020_V1' else .10,'reverse_m_s':.03,'angular_rad_s':.15}
            return expected if (self.source=='WEB' and self.state.get('motion_authorized') is True and raw==expected) else zero
        if profile in ('MAPPING_020_V1','MAPPING_020_V2'):
            expected={'linear_m_s':.20,'reverse_m_s':.03,'angular_rad_s':.05 if profile=='MAPPING_020_V1' else .15}
            return expected if (self.source=='KEYBOARD' and self.state.get('motion_authorized') is True and raw==expected) else zero
        if profile is not None:return zero
        legacy={'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30}
        if raw is None:return legacy
        if not isinstance(raw,dict) or self.state.get('motion_authorized') is not True:return zero
        if any(not finite(raw.get(k)) or not 0<=raw[k]<=v for k,v in legacy.items()):return zero
        return {k:raw[k] for k in legacy}
