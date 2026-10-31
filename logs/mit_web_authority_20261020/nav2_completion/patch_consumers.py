from pathlib import Path
p=Path('src/pi_esp32_bridge/pi_esp32_bridge/cmd_vel_usb.py');s=p.read_text();s=s.replace('from .commissioning_authorization import COMMAND_PROFILES','from .commissioning_authorization import COMMAND_PROFILES, NAV_SCOPE, selected_navigation_map_sha')
s=s.replace("scope not in ('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION')","scope not in ('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION',NAV_SCOPE)")
needle="                    approved = self.commissioning_gate.accept(token,"
s=s.replace(needle,"""                    if scope==NAV_SCOPE and (token['payload'].get('map_sha256')!=selected_navigation_map_sha()):
                        raise ValueError('Navigation map binding mismatch')
"""+needle)
s=s.replace("and self.command_owner_valid()\n                    and getattr(self, '_stop_confirmation_pending'", "and self.command_owner_valid()\n                    and (gate.manual_scope!=NAV_SCOPE or (gate.navigation_identity or {}).get('map_sha256')==selected_navigation_map_sha())\n                    and getattr(self, '_stop_confirmation_pending'",1)
s=s.replace("            if gate is not None:\n                had_permission", "            if gate is not None:\n                if gate.manual_scope==NAV_SCOPE and gate.manual_permission() and (gate.navigation_identity or {}).get('map_sha256')!=selected_navigation_map_sha():\n                    lock_transport_motion(self,'NAVIGATION_MAP_CHANGED')\n                had_permission",1)
s=s.replace("'manual_start_ready':self.manual_start_ready(),","'manual_start_ready':self.manual_start_ready(),\n                'navigation_start_ready':bool(gate and gate.manual_scope==NAV_SCOPE and gate.manual_permission('NAV2') and self.commissioning_stationary_verified() and self.manual_stop_transport_ready()),")
s=s.replace("'odometry_validation':'ENCODER_DEFERRED_NOT_VERIFIED' if gate and gate.manual_control_mode == MANUAL_OPEN_LOOP else 'UNKNOWN',","'odometry_validation':'VERIFIED_BY_SIGNED_NAV_REVIEW' if gate and gate.manual_scope==NAV_SCOPE and gate.manual_permission('NAV2') else 'ENCODER_DEFERRED_NOT_VERIFIED' if gate and gate.manual_control_mode == MANUAL_OPEN_LOOP else 'UNKNOWN',")
s=s.replace("gate.manual_scope in ('LOCAL_KEYBOARD','WEB_MANUAL_SESSION') and gate.manual_control_mode==MANUAL_OPEN_LOOP", "gate.manual_scope in ('LOCAL_KEYBOARD','WEB_MANUAL_SESSION',NAV_SCOPE) and (gate.manual_control_mode==MANUAL_OPEN_LOOP or gate.manual_scope==NAV_SCOPE)")
p.write_text(s)
p=Path('src/totet_command_arbiter/totet_command_arbiter/node.py');s=p.read_text();needle="    if approval.get('scope')=='WEB_MANUAL_SESSION':"
s=s.replace(needle,"""    if approval.get('scope')=='NAVIGATION_SUPERVISED':
        limits={'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30}
        valid=(approval.get('operation_mode')=='NAVIGATION_AUTO' and approval.get('control_mode')=='NAVIGATION_SUPERVISED'
            and approval.get('command_profile')=='NAV2_EXISTING_V1' and approval.get('allowed_sources')==['NAV2']
            and approval.get('acceptance_stage')=='NAVIGATION_ACCEPTANCE' and approval.get('odometry_trusted') is True
            and approval.get('limits')==limits and isinstance(approval.get('navigation_session_id'),str)
            and len(approval['navigation_session_id'])==32 and isinstance(approval.get('map_sha256'),str) and len(approval['map_sha256'])==64)
        return bool(valid),limits if valid else None
"""+needle,1)
needle="            if approval.get('scope')=='LOCAL_KEYBOARD':"
s=s.replace(needle,"""            if approval.get('scope')=='NAVIGATION_SUPERVISED':
                healthy=bool(fresh and self.key and context_ok and stage_valid and source=='NAV2'
                    and approval.get('authorized') is True and g.get('motion_permitted') is True
                    and g.get('core_telemetry_fresh') is True and boundary.get('require_arbiter') is True
                    and boundary.get('owner_fault') is False and uart.get('command_protocol')=='R1'
                    and uart.get('stop_confirmation_pending') is False and not self.graph()
                    and all(self.authority_context.get(k)==approval.get(k) for k in
                            ('navigation_session_id','client_sha256','map_sha256')))
"""+needle,1)
s=s.replace("        return healthy, start_proof, tx.get('last_stop_ack_mono') if fresh else None", "        if g.get('ultrasonic_role')=='OPTIONAL_TELEMETRY' and (g.get('manual_approval') or {}).get('scope')=='NAVIGATION_SUPERVISED':\n            start_proof=bool(healthy and tx.get('navigation_start_ready') is True)\n        return healthy, start_proof, tx.get('last_stop_ack_mono') if fresh else None")
s=s.replace("('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION'))","('MANUAL_SUPERVISED','LOCAL_KEYBOARD','WEB_MANUAL_SESSION','NAVIGATION_SUPERVISED'))")
p.write_text(s)
p=Path('src/totet_command_arbiter/totet_command_arbiter/client.py');s=p.read_text();needle="        if profile == 'WEB_MAPPING_010_V1':";s=s.replace(needle,"""        if profile == 'NAV2_EXISTING_V1':
            expected={'linear_m_s':.10,'reverse_m_s':.08,'angular_rad_s':.30}
            return expected if (self.source=='NAV2' and self.state.get('motion_authorized') is True and raw==expected) else zero
"""+needle);p.write_text(s)
p=Path('tools/commissioning_operator_approval.py');s=p.read_text();idx=s.index('REFS = ');s=s[:idx]+'''def navigation_review_payload(review, context, now=None):
    """Named operator evidence, never synthesized from telemetry frequency."""
    from pi_esp32_bridge.commissioning_authorization import NAV_SCOPE,NAV_PROFILE,NAV_LIMITS,NAV_CHECKS
    now=time.time() if now is None else now
    if not isinstance(review,dict) or not str(review.get('operator','')).strip():raise ValueError('Named navigation operator required')
    if any((review.get('checks') or {}).get(k) is not True for k in NAV_CHECKS):raise ValueError('Navigation physical/odometry checks PENDING')
    proofs=review.get('evidence_files') or {}
    for key in NAV_CHECKS:
        record=proofs.get(key) or {};path=Path(record.get('path',''))
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=record.get('sha256'):raise ValueError('Missing/mismatched evidence file: '+key)
    ttl=review.get('ttl_sec',120)
    if not finite(ttl) or not 0<ttl<=300:raise ValueError('Navigation TTL must be 1..300s')
    for k,n in [('navigation_session_id',32),('client_sha256',64),('map_sha256',64)]:
        value=context.get(k)
        if not isinstance(value,str) or len(value)!=n or any(x not in '0123456789abcdef' for x in value):raise ValueError('Current navigation session/map context required')
    return {'version':1,'scope':NAV_SCOPE,'operator':review['operator'],'context':dict(context['context']),
        'issued_at_unix':now,'expires_at_unix':now+ttl,'operation_mode':'NAVIGATION_AUTO','allowed_sources':['NAV2'],
        'control_mode':'NAVIGATION_SUPERVISED','command_profile':NAV_PROFILE,'limits':dict(NAV_LIMITS),
        **{k:context[k] for k in ('navigation_session_id','client_sha256','map_sha256')},
        'evidence_sha256':hashlib.sha256(canonical(review)).hexdigest(),'acceptance':{k:True for k in NAV_CHECKS}}


'''+s[idx:]
s=s.replace("choices=SCOPES,default=", "choices=tuple(SCOPES)+('NAVIGATION_SUPERVISED',),default=")
needle='        if args.interactive_manual:';s=s.replace(needle,"""        if args.scope=='NAVIGATION_SUPERVISED':
            from pi_esp32_bridge.commissioning_authorization import NAV_CHECKS
            if args.template:
                print(json.dumps({'operator':None,'ttl_sec':120,'checks':{k:False for k in NAV_CHECKS},
                    'evidence_files':{k:{'path':None,'sha256':None} for k in NAV_CHECKS}},indent=2));return 0
            if not args.review or not args.context:raise ValueError('Navigation review and API current context required')
            payload=navigation_review_payload(load_json(args.review),load_json(args.context))
            if not args.issue:print('NAVIGATION_REVIEW_VALID; not signed/loaded/ARM');return 0
            if not args.key or not args.output or not args.operator_approval_confirmed or args.operator_name!=payload['operator']:raise ValueError('Explicit named navigation approval required')
            ensure_distinct_operator_key(args.key,configured_mux_key_path())
            write_private_new(args.output,canonical(sign_payload(payload,read_private_file(args.key,32)))+b'\\n')
            print('Navigation receipt signed offline; no load/ARM/motion');return 0
"""+needle)
p.write_text(s)
