from pathlib import Path
p=Path('src/totet_command_arbiter/totet_command_arbiter/client.py');s=p.read_text();needle="        if profile in ('MAPPING_020_V1','MAPPING_020_V2'):";assert needle in s;s=s.replace(needle,"""        if profile == 'WEB_MAPPING_010_V1':
            expected={'linear_m_s':.10,'reverse_m_s':.03,'angular_rad_s':.15}
            return expected if (self.source=='WEB' and self.state.get('motion_authorized') is True and raw==expected) else zero
"""+needle);p.write_text(s)
p=Path('start_mapping_tmux.sh');s=p.read_text();s=s.replace('# Frozen deployed artifacts: Bridge overlay follows V2, which has an older Bridge.','# Frozen V3.2 deployment: refuse legacy fallback after reboot.').replace('logs/manual_policy_20261018/teleop_session_150604Z/install/setup.bash','logs/mit_web_authority_20261020/install/setup.bash').replace('logs/manual_policy_20261018/mcu_stop_152537Z/install/setup.bash','logs/mit_web_authority_20261020/install/setup.bash');p.write_text(s)
p=Path('mobile_app/backend/agv_mobile_api.py');s=p.read_text();needle='def manual_open_loop_status(status):';assert needle in s
s=s.replace(needle,'''def initial_pose_comparison(requested, estimated):
    """Reported AMCL offset, never a physical accuracy certification."""
    valid = (isinstance(requested, dict) and isinstance(estimated, dict)
        and requested.get('frame') == estimated.get('frame') == 'map'
        and estimated.get('available') is True
        and all(type(p.get(k)) in (int,float) and math.isfinite(p[k])
                for p in (requested,estimated) for k in ('x','y','yaw_deg')))
    if not valid:return {'available':False,'requested':requested}
    dx,dy=estimated['x']-requested['x'],estimated['y']-requested['y']
    return {'available':True,'requested':dict(requested),'estimated':dict(estimated),
            'dx_m':dx,'dy_m':dy,'distance_m':math.hypot(dx,dy),
            'yaw_delta_deg':normalize_yaw_deg(estimated['yaw_deg']-requested['yaw_deg'])}


'''+needle)
s=s.replace("open_loop=bool(optional_sonar and mapping and source=='KEYBOARD' and manual_open_loop_status(rs))","open_loop=bool(optional_sonar and mapping and source in ('KEYBOARD','WEB') and manual_open_loop_status(rs))")
a="""            checks= [('MANUAL_APPROVAL',self.manual_motion_ready(s),
                      'Thiếu approval MANUAL_SUPERVISED hợp lệ cho boot/connection, nguồn hoặc transport hiện tại')] + checks[3:]"""
b="""            authority_checks = [('MANUAL_APPROVAL',self.manual_motion_ready(s),
                      'Thiếu signed manual session hợp lệ cho boot/connection, nguồn hoặc transport hiện tại')]
            if not mapping:
                # No autonomous receipt schema is deployed. A mapping receipt
                # must never be upgraded into NAV2 authority by UI readiness.
                authority_checks = [
                    ('NAVIGATION_AUTHORIZATION',False,
                     'NAVIGATION_AUTHORIZATION_NOT_IMPLEMENTED: WEB/KEYBOARD mapping receipt không cấp quyền NAV2'),
                    ('ODOMETRY_UNVERIFIED',False,
                     'NAVIGATION_ACCEPTANCE_PENDING: encoder/odometry chưa được nghiệm thu cho tự hành')]
            checks=authority_checks+checks[3:]"""
assert a in s;s=s.replace(a,b)
s=s.replace("'Chưa có approval chuyển động cho boot/context hiện tại'","'Chưa có approval chuyển động cho boot/context hiện tại'")
# Record immutable requested coordinates separately from AMCL output.
s=s.replace('"localization_confirmation": dict(self.localization_confirmation),','"localization_confirmation": dict(self.localization_confirmation),\n                "initial_pose_comparison": initial_pose_comparison(getattr(self,"initial_pose_request",None), self.amcl_pose),')
s=s.replace('            self.localization_required = True\n            self.initial_pose_requested_at = requested_time',"            self.initial_pose_request = {'frame':'map','x':float(x),'y':float(y),'yaw_deg':normalize_yaw_deg(yaw_deg)}\n            self.localization_required = True\n            self.initial_pose_requested_at = requested_time")
s=s.replace('return {"ok": True, "published": True, "frame": "map",','return {"ok": True, "published": True, "frame": "map",\n                "requested_pose":{"frame":"map","x":float(request.x),"y":float(request.y),"yaw_deg":normalize_yaw_deg(request.yaw_deg)},')
# MUX-aware global STOP retains existing latch and avoids legacy direct Twist publisher.
a='''    def stop(self) -> dict[str, Any]:
        if self.command_mux is not None:self.command_mux.stop()'''
b='''    def stop(self) -> dict[str, Any]:
        if self.command_mux is not None:
            with self.lock:
                if self.stop_status['state'] != 'STOPPING':
                    rs=(self.snapshot().get('robot_safety') or {}).get('status') or {}
                    self.stop_mux_ack_baseline=(rs.get('stop_transaction') or {}).get('last_stop_ack_mono')
                    self.stop_mux_requested_at=time.monotonic()
            self.command_mux.stop()'''
assert a in s;s=s.replace(a,b)
a='''    def _safe_stop_worker(self) -> None:
        try:
            result = subprocess.run'''
b='''    def _safe_stop_worker(self) -> None:
        try:
            if self.command_mux is not None:
                deadline=time.monotonic()+5
                confirmed=False
                while time.monotonic()<deadline:
                    s=self.snapshot();robot=s.get('robot_safety') or {};rs=robot.get('status') or {}
                    tx=rs.get('stop_transaction') or {};uart=rs.get('uart') or {};m=self.command_mux.snapshot()
                    sent,ack=tx.get('last_stop_sent_mono'),tx.get('last_stop_ack_mono')
                    baseline=getattr(self,'stop_mux_ack_baseline',None)
                    fresh_ack=bool(all(type(x) in (int,float) and math.isfinite(x) for x in (sent,ack))
                        and getattr(self,'stop_mux_requested_at',float('inf'))<=sent<=ack<=time.monotonic()
                        and time.monotonic()-ack<=5 and (baseline is None or ack>baseline))
                    confirmed=bool(fresh_ack and robot.get('fresh') is True and rs.get('core_telemetry_fresh') is True
                        and uart.get('stop_confirmation_pending') is False and s.get('safety_stop') is True
                        and m.get('available') and not m.get('graph_errors') and m.get('armed') is False
                        and m.get('last_output')==[0.,0.] and m.get('active_source') is None and m.get('requested_source') is None
                        and not s.get('active_goal') and not s.get('cancel_pending')
                        and all((s.get('esp32',{}).get('telemetry',{}).get(k) or {}).get('available') is True
                            and s['esp32']['telemetry'][k].get('value')==0 for k in ('pwm_left','pwm_right')))
                    if confirmed:break
                    time.sleep(.05)
                with self.lock:
                    self.stop_status={'state':'STOPPED' if confirmed else 'UNCONFIRMED','confirmed':confirmed,
                        'message':'MUX STOP/ACK và ZERO đã xác nhận; không chứng nhận dừng dưới tải' if confirmed else
                            'STOP đã gửi qua MUX; thiếu ACK/ZERO/cancel proof. Giữ khóa.'}
                return
            result = subprocess.run'''
assert a in s;s=s.replace(a,b);p.write_text(s)
p=Path('mobile_app/web_control/app.js');s=p.read_text();a="    if(!s?.ultrasonic?.guard_fresh || dataAge()>.5 || s.ultrasonic.guard?.blocked!==false)reasons.push('Siêu âm/guard chưa hợp lệ hoặc đang khóa bảo vệ');";assert a in s
s=s.replace(a,"""    const robot=s?.robot_safety,rs=robot?.status;
    if(rs?.ultrasonic_role==='OPTIONAL_TELEMETRY'){
      if(!robot.fresh || rs.core_telemetry_fresh!==true || dataAge()>.5)reasons.push('Core telemetry/transport quá cũ');
      if(rs.manual_approval?.authorized!==true || rs.motion_permitted!==true)reasons.push('Signed motion authority chưa hợp lệ cho nguồn hiện tại');
    }else if(!s?.ultrasonic?.guard_fresh || dataAge()>.5 || s.ultrasonic.guard?.blocked!==false)reasons.push('Siêu âm/guard chưa hợp lệ hoặc đang khóa bảo vệ');""")
s=s.replace("if(!allowLocked && !(p.kind==='initial_pose'?canSessionCommand():canCommand())) throw new Error((p.kind==='initial_pose'?sessionReasons():motionReasons()).join('\\n'));","if(!allowLocked && !canSessionCommand()) throw new Error(sessionReasons().join('\\n'));")
needle='    if(mapping)$("localizationProgress").textContent="NOT_REQUIRED_IN_MAPPING — pose từ SLAM/TF, không yêu cầu AMCL.";';assert needle in s
s=s.replace(needle,'''    const comparison=s.initial_pose_comparison;
    if(comparison?.available && !mapping){const r=comparison.requested,e=comparison.estimated;
      $("localizationProgress").textContent+=` Đã gửi map: X ${fmt(r.x,3)}, Y ${fmt(r.y,3)}, yaw ${fmt(r.yaw_deg,1)}°. AMCL: X ${fmt(e.x,3)}, Y ${fmt(e.y,3)}, yaw ${fmt(e.yaw_deg,1)}°. Lệch ${fmt(comparison.distance_m,3)} m / ${fmt(comparison.yaw_delta_deg,1)}°; ước lượng sau hội tụ, chưa chứng nhận vị trí thật.`;}
'''+needle);p.write_text(s)
