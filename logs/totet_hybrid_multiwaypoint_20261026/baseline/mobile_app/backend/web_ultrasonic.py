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


def explain_blockers(guard, guard_fresh, channels=None):
    """Read-only reasons: VALID samples do not prove GPIO/mounting or grant motion."""
    g=guard if isinstance(guard,dict) else {};comm=g.get('commissioning') or {}
    reported=bool(g)
    approval_known=bool(reported and guard_fresh and isinstance(g.get('commissioning'),dict))
    commissioning_required=g.get('ultrasonic_role')!='OPTIONAL_TELEMETRY'
    codes=[];details=[]
    def add(code,reason,channel=None):
        if code not in codes:codes.append(code)
        details.append({'code':code,'reason':reason,**({'channel':channel} if channel else {})})
    if not reported:add('GUARD_UNAVAILABLE','Chưa nhận trạng thái Bridge; commissioning/key chưa xác định')
    if not guard_fresh:add('STALE','Guard RPC không mới; không dùng số đo cũ để CLEAR')
    channels=(g.get('channels') or {}) if channels is None else channels
    fresh_measurements=True
    for name in ('left','center','right'):
        c=channels.get(name) or {};state=c.get('state','UNAVAILABLE');age=c.get('age_sec')
        code={'INVALID':'SENSOR_INVALID','STALE':'STALE','UNAVAILABLE':'SENSOR_UNAVAILABLE','CAUTION':'OBSTACLE','DANGER':'OBSTACLE'}.get(state)
        if state=='VALID' and (not isinstance(age,(int,float)) or not math.isfinite(age) or not 0<=age<=.5):code='STALE'
        fresh_measurements=bool(fresh_measurements and state=='VALID' and code is None)
        if code:add(code,f"{name}: {state}; nguồn đo {c.get('source_state','UNAVAILABLE')}; tuổi {age}",name)
    if g.get('measurement_age_verified') is not True:add('MEASUREMENT_AGE_UNVERIFIED','Tuổi TEL không thay tuổi phép đo UST')
    if approval_known and commissioning_required and comm.get('commissioned') is not True:add('COMMISSIONING_PENDING','Chưa chấp nhận hồ sơ vật lý/firmware của boot và connection hiện tại')
    elif approval_known and commissioning_required and comm.get('motion_authorized') is not True:add('MOTION_APPROVAL_PENDING','Commissioning đã nhận; approval motion riêng chưa được cấp')
    for name,item in ((comm.get('approval_files') or {}) if approval_known and commissioning_required else {}).items():
        state=item.get('state')
        if state in ('PATH_UNCONFIGURED','NOT_PROVISIONED','INVALID_PRIVATE_FILE'):
            code=('OPERATOR_KEY_'+state) if name=='key' else ('APPROVAL_'+state)
            add(code,f'{name}: {state}; chưa phải hồ sơ ký được chấp nhận')
    if approval_known and commissioning_required and not comm.get('approval_files') and comm.get('operator_key_configured') is not True:
        add('OPERATOR_KEY_UNAVAILABLE','Bridge chưa có commissioning key; đây là key riêng, không dùng key MUX')
    for code in g.get('reason_codes') or []:
        if code in ('RELEASE_DISTANCE_PENDING','RELEASE_SETTLE_PENDING','UST_ORDER_INVALID'):
            add(code,'Cần cửa sổ đo mới, cùng epoch, ba kênh >= release; không tự ACK')
    if (g.get('uart') or {}).get('stop_confirmation_pending') is True:
        add('UART_STOP_ACK_PENDING','Chưa xác nhận STOP ACK; không release/ARM')
    gpio=g.get('gpio_verified') if guard_fresh else None
    if gpio is False:add('GPIO_UNVERIFIED','Có trạng thái GPIO chưa được nghiệm thu rõ ràng')
    return {'codes':codes,'details':details,
            'measurement_release_ready':bool(guard_fresh and fresh_measurements and (g.get('measurement_release_ready') is True or comm.get('measurement_release_ready') is True)),
            'hardware_commissioned':bool(approval_known and comm.get('commissioned') is True),
            'commissioning_state':'NOT_REQUIRED' if not commissioning_required else 'UNKNOWN' if not approval_known else 'ACCEPTED' if comm.get('commissioned') is True else 'PENDING',
            'runtime_hardware_enabled':bool(guard_fresh and g.get('hardware_verified') is True),
            'gpio_verification':'VERIFIED_BY_EXPLICIT_STATUS' if gpio is True else 'UNVERIFIED_BY_EXPLICIT_STATUS' if gpio is False else 'NOT_SEPARATELY_REPORTED',
            'restriction_scope':'MOTION',
            'independent_operations':['WEB_MONITOR','MUX_SOURCE_SELECTION','SLAM_OBSERVATION'],
            'grants_motion':False}
