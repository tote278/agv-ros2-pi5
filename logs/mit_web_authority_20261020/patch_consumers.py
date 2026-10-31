from pathlib import Path
R=Path(__file__).parent/'staging'
p=R/'src/totet_command_arbiter/totet_command_arbiter/node.py';s=p.read_text();key="    if approval.get('scope')=='LOCAL_KEYBOARD':"
pos=s.index(key)
s=s[:pos]+'''    if approval.get('scope')=='WEB_MANUAL_SESSION':
        session=approval.get('web_session_id')
        expected={'linear_m_s':.10,'reverse_m_s':.03,'angular_rad_s':.15}
        valid=(approval.get('acceptance_stage')=='WEB_SESSION'
            and approval.get('control_mode')=='MANUAL_OPEN_LOOP'
            and approval.get('command_profile')=='WEB_MAPPING_010_V1'
            and approval.get('allowed_sources')==['WEB']
            and approval.get('operator_stationary_observed') is False
            and approval.get('physical_verification')=='NOT_ASSERTED_BY_WEB_AUTH'
            and approval.get('odometry_trusted') is False and approval.get('limits')==expected
            and isinstance(session,str) and len(session)==32 and all(c in '0123456789abcdef' for c in session))
        return bool(valid),expected if valid else None
'''+s[pos:]
s=s.replace("('MANUAL_SUPERVISED','LOCAL_KEYBOARD')", "('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION')")
needle="            if approval.get('scope')=='LOCAL_KEYBOARD':"
s=s.replace(needle,"""            if approval.get('scope')=='WEB_MANUAL_SESSION':
                healthy=bool(healthy and source=='WEB' and isinstance(self.authority_context,dict)
                    and self.authority_context.get('web_session_id')==approval.get('web_session_id'))
"""+needle)
p.write_text(s)
p=R/'src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py';s=p.read_text()
s=s.replace("('MANUAL_SUPERVISED','LOCAL_KEYBOARD')", "('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION')")
s=s.replace("gate and gate.manual_permission('KEYBOARD')", "gate and (gate.manual_permission('KEYBOARD') or gate.manual_scope=='WEB_MANUAL_SESSION' and gate.manual_permission('WEB'))")
s=s.replace("gate.manual_stationary_observed or gate.manual_scope=='LOCAL_KEYBOARD'", "gate.manual_stationary_observed or gate.manual_scope in ('LOCAL_KEYBOARD','WEB_MANUAL_SESSION')")
# Apply the SAME existing zero execution barrier to WEB, without touching algorithm.
s=s.replace("gate.manual_scope=='LOCAL_KEYBOARD' and gate.manual_control_mode", "gate.manual_scope in ('LOCAL_KEYBOARD','WEB_MANUAL_SESSION') and gate.manual_control_mode")
p.write_text(s)
p=R/'mobile_app/backend/agv_mobile_api.py';s=p.read_text();pos=s.index("    if isinstance(a,dict) and a.get('scope')=='LOCAL_KEYBOARD':")
s=s[:pos]+'''    if isinstance(a,dict) and a.get('scope')=='WEB_MANUAL_SESSION':
        session=a.get('web_session_id')
        return bool(a.get('authorized') is True and a.get('operation_mode')=='MAPPING_MANUAL'
            and a.get('control_mode')=='MANUAL_OPEN_LOOP' and a.get('acceptance_stage')=='WEB_SESSION'
            and a.get('command_profile')=='WEB_MAPPING_010_V1' and a.get('allowed_sources')==['WEB']
            and a.get('operator_stationary_observed') is False and a.get('odometry_trusted') is False
            and a.get('physical_verification')=='NOT_ASSERTED_BY_WEB_AUTH'
            and isinstance(session,str) and len(session)==32 and all(c in '0123456789abcdef' for c in session)
            and a.get('limits')=={'linear_m_s':.10,'reverse_m_s':.03,'angular_rad_s':.15})
'''+s[pos:]
s=s.replace("('MANUAL_SUPERVISED','LOCAL_KEYBOARD')", "('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION')")
p.write_text(s)
