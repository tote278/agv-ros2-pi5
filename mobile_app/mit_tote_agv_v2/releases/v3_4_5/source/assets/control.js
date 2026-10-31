/* HTTP_APP lifecycle and sequenced manual intents. No browser fetch/ROS/WS.
 * Contract reused from V3.3; native MIT Web components carry every JSON request.
 * One native Clock runs HTTP_APP heartbeat independently of JS/render and calls tick().
 */
"use strict";
(function (root) {
  const DEFAULT_API = "http://100.109.41.107:8765";
  const PROFILE = "WEB_MAPPING_010_V1";
  const ROUTES = Object.freeze({
    status: "/api/v1/status", state: "/api/v1/control/state",
    caps: "/api/v1/control/capabilities", auth: "/api/v1/control/session",
    logout: "/api/v1/control/session/logout", link: "/api/v1/control/connection",
    close: "/api/v1/control/connection", authority: "/api/v1/control/web_authority",
    release: "/api/v1/control/web_authority", arm: "/api/v1/control/arm",
    motion: "/api/v1/teleop", zero: "/api/v1/teleop", stop: "/api/v1/stop",
    meta: "/api/v1/map/meta"
  });
  function apiURL(value) {
    const u = new URL(String(value).trim());
    if (!/^https?:$/.test(u.protocol) || u.username || u.password || u.search || u.hash || u.pathname !== "/")
      throw new Error("Địa chỉ cần dạng http://HOST:PORT, không thêm đường dẫn hoặc thông tin đăng nhập.");
    return u.origin;
  }
  const finite = x => typeof x === "number" && Number.isFinite(x);
  const cap = (x, ceiling) => finite(x) && x >= 0 ? Math.min(x, ceiling) : 0;
  const REVOKE_ERRORS = new Set(["AUTH_REQUIRED", "PIN_EXPIRED", "SESSION_EXPIRED", "APP_CONNECTION_INVALID",
    "CONNECTION_EXPIRED", "CONNECTION_NOT_OWNED", "WEB_CONNECTION_EXPIRED", "WEB_SOURCE_LEASE_LOST",
    "SOURCE_LEASE_LOST", "STALE_COMMAND_EPOCH", "WEB_NOT_OWNER_OR_RELEASING", "CONTROL_LOCKED",
    "MANUAL_START_BLOCKED", "OPERATOR_SESSION_INVALID", "SOURCE_OWNED_BY_ANOTHER_SESSION"]);
  class Controller {
    constructor(bridge, clock, changed) {
      this.bridge = bridge; this.now = clock || (() => performance.now()); this.changed = changed || (() => {});
      this.base = DEFAULT_API; this.theme = "dark"; this.tab = "robot";
      this.connected = false; this.online = false; this.foreground = true; this.token = "";
      this.connection = ""; this.commandEpoch = null; this.motionSeq = 0; this.pingSeq = 0;
      this.status = null; this.state = null; this.caps = null; this.meta = null;
      this.statusAt = -Infinity; this.stateAt = -Infinity; this.lastTick = -Infinity;
      this.lastPing = -Infinity; this.lastStatus = -Infinity; this.lastState = -Infinity;
      this.lastMotionAt = -Infinity;
      this.nativeTrip = 0; this.inputGeneration = 0; this.lastZeroSequence = -1;
      this.leaseUntil = -Infinity; this.transportAt = -Infinity; this.startProofRequired = false;
      this.diagnostics = []; this.releaseDiagnostics = []; this.httpDiagnostics = []; this.inputFocused = true;
      this.armPendingState = false; this.armOutcomeAt = -Infinity; this.armStateAfterId = 0;
      this.armReconcile = null;
      this.telemetryGeneration = 0;
      this.netEpoch = 1; this.actionEpoch = 0; this.nextId = 0;
      this.pending = new Map(); this.channels = new Map(); this.speed = .10;
      this.held = null; this.pointer = null; this.acquiring = false; this.releasing = false;
      this.blocked = true; this.physicalChecked = false; this.acquiredAt = -Infinity; this.message = "Kết nối để xem dữ liệu thật.";
      this.permissionError = ""; this.apiError = ""; this.contract = "Chưa kiểm tra API contract.";
      this.pinMessage = "Chưa đăng nhập PIN."; this.mapError = "";
    }
    trace(event, detail = {}) {
      // Never token/PIN/key/request body/receipt. Connection ID is diagnostic, not authorization.
      const rs = this.status?.robot_safety?.status, tx = rs?.stop_transaction, mux = this.status?.control?.command_mux;
      const d = {at_ms: Math.round(this.now()), wall_ms: Date.now(), event, ...detail,
        telemetry_generation: this.telemetryGeneration, action_epoch: this.actionEpoch,
        native_trip: this.nativeTrip, input_generation: this.inputGeneration,
        connection_id: this.connection, generation: this.inputGeneration,
        command_epoch: this.commandEpoch, held: this.held, phase: this.state?.web_authority?.phase,
        owner_self: this.isOwned(), armed: this.state?.armed === true,
        source: mux?.active_source, mux_phase: mux?.phase, lease_id: mux?.lease_id,
        mux_reason: mux?.reason, mux_armed: mux?.armed,
        status_age_ms: this.now() - this.statusAt, state_age_ms: this.now() - this.stateAt,
        clock_age_ms: this.now() - this.lastTick, heartbeat_proof_remaining_ms: this.leaseUntil - this.now(),
        status_command_epoch: this.status?.control?.command_epoch, state_command_epoch: this.state?.command_epoch,
        state_reason: this.state?.web_authority?.reason, input_focused: this.inputFocused,
        foreground: this.foreground, blocked: this.blocked, start_proof_required: this.startProofRequired,
        arm_pending: this.armPendingState,
        mux_generation: mux?.generation, heartbeat_age_sec: this.state?.web_authority?.heartbeat_age_sec,
        grant_authorized: rs?.manual_approval?.authorized, grant_profile: rs?.manual_approval?.command_profile,
        uart_epoch: rs?.context?.connection_epoch_nonce, authorization_epoch: rs?.context?.epoch_nonce,
        last_stop_sent_mono: tx?.last_stop_sent_mono, last_stop_ack_mono: tx?.last_stop_ack_mono,
        manual_start_ready: tx?.manual_start_ready, stop_confirmation_pending: rs?.uart?.stop_confirmation_pending};
      this.diagnostics.push(d); if (this.diagnostics.length > 160) this.diagnostics.shift();
      if (event.startsWith("RELEASE_")) { this.releaseDiagnostics.push(d); if (this.releaseDiagnostics.length > 128) this.releaseDiagnostics.shift(); }
      if (["HTTP_REQUEST", "HTTP_RESULT", "HTTP_FAILURE"].includes(event)) {
        this.httpDiagnostics.push(d); if (this.httpDiagnostics.length > 128) this.httpDiagnostics.shift();
      }
      if (typeof window !== "undefined") console.info("TOTET_MIT", JSON.stringify(d));
    }
    pauseInput(reason) {
      this.trace("INPUT_PAUSE", {reason}); this.releaseTouch();
      this.notify(reason || "Input đã dừng; chờ dữ liệu mới và nhấn lại. Quyền theo trạng thái server.");
    }
    manageHeartbeat(enabled, connection = this.connection) {
      if (connection) this.bridge({type: "heartbeat", enabled: !!enabled, connection,
        token: enabled ? this.token : "", base: this.base});
    }
    heartbeat(connection, code, raw, sentWall) {
      if (!this.connection || connection !== this.connection) return;
      let data; try { data = typeof raw === "string" ? JSON.parse(raw) : raw; } catch (_) { data = null; }
      const age = Date.now() - sentWall;
      this.trace("HTTP_APP_HEARTBEAT", {code, age_ms: age});
      if (code >= 200 && code < 300 && data?.connection_id === connection && finite(age) && age >= 0 && age < 500) {
        this.leaseUntil = Math.max(this.leaseUntil, this.now() + 500 - age);
        this.transportAt = this.now(); this.online = true; return;
      }
      if (code >= 400 && code < 500) {
        this.permissionError = data?.detail?.code || "HTTP_APP_REJECTED";
        if (code === 401 || ["AUTH_REQUIRED", "CONNECTION_NOT_OWNED", "CONNECTION_EXPIRED"].includes(data?.detail?.code)) {
          this.releaseAuthority("Backend từ chối heartbeat: " + this.permissionError,
            {caller: "heartbeat", trigger: this.permissionError, kind: "fault"}); return;
        }
      }
      this.pauseInput("Heartbeat chưa được xác nhận; ngừng input, chờ lease/server. Không phát lại lệnh.");
    }
    heartbeatExpired(connection, trip, at) {
      if (!this.connection || connection !== this.connection) return;
      this.nativeTrip = trip;
      this.releaseAuthority("Native không xác nhận được heartbeat HTTP_APP trong 500ms: khóa và dừng phiên riêng.",
        {caller: "native.Heartbeat", trigger: "NATIVE_HEARTBEAT_UNCONFIRMED", kind: "fault"});
    }
    notify(message) { if (message) this.message = message; this.changed(this); }
    nativeRisk(value) { this.bridge({type: "ownership", value: !!value}); }
    request(channel, body, extra = {}) {
      if (this.channels.has(channel) || !ROUTES[channel]) return false;
      if (["release", "close"].includes(channel) && (!["operator", "exit", "fault"].includes(extra.releaseKind) || !extra.releaseTrigger)) {
        this.trace("RELEASE_SUPPRESSED", {caller: "request", trigger: "MISSING_RELEASE_INTENT"}); return false;
      }
      const id = ++this.nextId, url = this.base + ROUTES[channel] + "?v34=" + this.netEpoch + "-" + id;
      const request = {type: "request", channel, url, base: this.base,
        method: body === undefined ? "GET" : "POST", token: channel === "stop" ? "" : this.token,
        body: JSON.stringify(body === undefined ? {} : body), nativeTrip: this.nativeTrip,
        inputGeneration: this.inputGeneration, issuedAt: Date.now(), nonce: this.netEpoch + "-" + id,
        ...(["release", "close"].includes(channel) ? {releaseKind: extra.releaseKind, releaseTrigger: extra.releaseTrigger,
          releaseCaller: extra.releaseCaller, connectionId: body?.connection_id, phase: this.state?.web_authority?.phase || "UNKNOWN"} : {})};
      const timeout = ["motion", "link"].includes(channel) ? 280 : ["status", "state"].includes(channel) ? 1100 : 4200;
      const p = {channel, url, inputGeneration: this.inputGeneration, at: this.now(), wallAt: request.issuedAt, timeout, net: this.netEpoch, action: this.actionEpoch,
        token: this.token, connection: this.connection, telemetryGeneration: this.telemetryGeneration, body, ...extra};
      this.pending.set(url, p); this.channels.set(channel, url);
      if (["arm", "authority", "motion", "zero"].includes(channel)) this.trace("HTTP_REQUEST", {
        channel, endpoint: ROUTES[channel], request_id: request.nonce, action: body?.action,
        sequence: body?.sequence, request_command_epoch: body?.command_epoch});
      if (channel === "release") this.trace("RELEASE_DISPATCH", {caller: extra.releaseCaller, trigger: extra.releaseTrigger, kind: extra.releaseKind});
      this.bridge(request); return true;
    }
    restore(raw) {
      let p = {}; try { p = typeof raw === "string" ? JSON.parse(raw) : raw; } catch (_) { /* safe defaults */ }
      try { this.base = apiURL(p?.api || DEFAULT_API); } catch (_) { this.base = DEFAULT_API; }
      this.theme = p?.theme === "light" ? "light" : "dark";
      this.bridge({type: "configure", base: this.base}); this.notify();
    }
    save() { this.bridge({type: "storage", api: this.base, theme: this.theme}); }
    setTheme(theme) { this.theme = theme === "light" ? "light" : "dark"; this.save(); this.notify(); }
    setAPI(value) {
      const base = apiURL(value);
      if (this.connected || this.token || this.connection) this.disconnect();
      this.base = base; this.bridge({type: "configure", base}); this.save();
      this.meta = null; this.notify("Đã lưu API. Bấm Kết nối để kiểm tra.");
    }
    connect() {
      if (this.connected) return;
      this.netEpoch++; this.actionEpoch++; this.pending.clear(); this.channels.clear();
      this.commandEpoch = null; this.leaseUntil = this.transportAt = -Infinity;
      this.armPendingState = false; this.armReconcile = null; this.startProofRequired = false;
      this.token = ""; this.state = this.status = this.caps = this.meta = null;
      this.stateAt = this.statusAt = -Infinity; this.online = false; this.connected = true;
      this.connection = ""; this.blocked = true; this.releasing = false; this.acquiring = false;
      this.apiError = this.permissionError = ""; this.contract = "Đang đọc capabilities và control/state…";
      this.lastStatus = this.lastState = this.now(); this.request("status"); this.request("state"); this.request("caps");
      this.notify("Đang kiểm tra API…");
    }
    disconnect() {
      this.releaseAuthority("Đã ngắt kết nối; chờ backend STOP/thu hồi quyền nếu có.", {caller: "disconnect", trigger: "OPERATOR_DISCONNECT", kind: "exit"});
      if (this.token) this.request("logout", {});
      this.connected = this.online = false; this.token = ""; this.connection = "";
      this.commandEpoch = null;
      this.actionEpoch++; this.netEpoch++; this.pending.clear(); this.channels.clear();
      this.state = this.status = this.caps = this.meta = null; this.statusAt = this.stateAt = -Infinity;
      this.physicalChecked = false; this.nativeRisk(false); this.notify("Đã ngắt kết nối.");
    }
    login(pin) {
      if (!this.connected || !this.online || this.token || !String(pin).trim() || this.channels.has("auth")) return false;
      this.pinMessage = "Đang xác thực PIN…";
      // PIN is sent once; never copied to preferences or retained as controller state.
      this.request("auth", {pin: String(pin)}, {actionBound: true}); this.notify(); return true;
    }
    logout() {
      this.releaseAuthority("Đã yêu cầu dừng và đăng xuất.", {caller: "logout", trigger: "OPERATOR_LOGOUT", kind: "exit"});
      if (this.token) this.request("logout", {});
      this.token = ""; this.state = null; this.actionEpoch++; this.physicalChecked = false;
      this.pinMessage = "Đã đăng xuất. PIN không được lưu."; this.notify();
    }
    isOwned() { return !!(this.connection && this.state?.web_authority?.owned && this.state.web_authority.connection_id === this.connection); }
    risk() { return !!(this.held || this.acquiring || this.isOwned()); }
    fresh() { return this.connected && this.online && this.foreground && this.now() - this.statusAt <= 1400 && this.now() - this.stateAt <= 900; }
    limits() {
      const l = this.state?.web_authority?.limits;
      return {forward: cap(l?.linear_m_s, .10), reverse: cap(l?.reverse_m_s, .03), angular: cap(l?.angular_rad_s, .15)};
    }
    canDrive() {
      const s = this.status, c = this.state, w = c?.web_authority, m = s?.control?.command_mux, l = this.limits();
      return !!(this.tab === "drive" && this.inputFocused && this.fresh() && this.now() - this.lastTick <= 230 && this.token && this.connection
        && !this.blocked && !this.armPendingState && !this.startProofRequired && this.now() <= this.leaseUntil && !this.releasing && !this.acquiring && this.physicalChecked
        && c?.session_valid === true && c.arm_owned === true && c.armed === true
        && c.connection_id === this.connection && Number.isInteger(this.commandEpoch)
        && w?.source === "WEB" && w.phase === "READY" && w.owned === true && w.ready === true && w.armed === true
        && w.connection_id === this.connection && w.command_profile === PROFILE
        && finite(w.expires_in_sec) && w.expires_in_sec > 0 && finite(w.idle_remaining_sec) && w.idle_remaining_sec > 0
        && s?.ros_ready === true && s.safety_available === true && s.robot_safety?.fresh === true
        && s.control?.commands_enabled === true && s.control.live_locked === false
        && s.control.command_epoch === this.commandEpoch && s.hardware_stop !== true && s.safety_fault !== true
        && m?.available === true && !m.graph_errors?.length && m.phase === "SELECTED" && m.active_source === "WEB" && m.armed === true
        && !["STOPPING", "UNCONFIRMED"].includes(s.stop_status?.state) && !s.active_goal && !s.cancel_pending
        && l.forward > 0 && l.reverse > 0 && l.angular > 0);
    }
    acquire() {
      if (this.tab !== "drive" || !this.fresh() || !this.token || !this.state?.session_valid
        || this.acquiring || this.releasing || this.connection || !this.caps?.manual_drive || this.caps?.live_commands_locked
        || !Number.isInteger(this.commandEpoch)) return false;
      const mux = this.status?.control?.command_mux, wa = this.state.web_authority;
      if (!mux?.available || mux.active_source || mux.requested_source || (wa?.phase && wa.phase !== "NONE")) {
        this.permissionError = "Nguồn đang bận hoặc MUX chưa sẵn sàng; không chiếm quyền Web/Pi."; this.notify(); return false;
      }
      this.actionEpoch++; this.fenceTelemetry("ACQUIRE_BEGIN"); this.blocked = true; this.acquiring = true; this.acquiredAt = this.now(); this.permissionError = "";
      this.nativeRisk(true);
      this.request("link", {action: "open", client_id: "TOTET_MIT_V3_4_5"}, {kind: "open", actionBound: true});
      this.notify("Đang mở phiên HTTP_APP; chưa ARM."); return true;
    }
    canPrepare() {
      // Stable throughout a held gesture, including gaps between HTTP requests.
      return !!(this.fresh() && this.isOwned() && this.state?.web_authority?.phase === "READY"
        && !this.held && !this.releasing && !this.acquiring && !this.armPendingState
        && !["arm", "authority", "motion", "zero"].some(k => this.channels.has(k)));
    }
    fenceTelemetry(reason) {
      this.telemetryGeneration++;
      this.stateAt = this.statusAt = -Infinity;
      this.lastState = this.lastStatus = -Infinity;
      this.trace("TELEMETRY_FENCE", {reason});
    }
    prepare() {
      if (!this.canPrepare()) { this.trace("PREPARE_REJECTED", {caller: "prepare", trigger: "INPUT_OR_AUTHORITY_BUSY"}); return false; }
      this.trace("PREPARE_INTENT", {caller: "prepare", trigger: "EXPLICIT_PREPARE"});
      this.fenceTelemetry("PREPARE_BEGIN");
      this.releaseTouch(); this.blocked = true; this.permissionError = "";
      this.request("authority", {action: "prepare", connection_id: this.connection, command_epoch: this.commandEpoch},
        {kind: "prepare", actionBound: true});
      this.notify("Đang yêu cầu STOP ACK mới; cần thao tác ARM riêng nếu backend yêu cầu."); return true;
    }
    alreadyArmed() {
      return this.state?.armed === true || this.state?.web_authority?.armed === true
        || this.status?.control?.command_mux?.armed === true;
    }
    needsStopProof() {
      const failed = this.state?.arm_gate?.checks?.filter(q => q.state === "FAIL") || [];
      return !!(this.isOwned() && failed.length && failed.every(q => q.code === "UART_STOP_PROOF"));
    }
    canArm() {
      const w = this.state?.web_authority;
      return !!(this.fresh() && this.physicalChecked && this.isOwned() && !this.releasing && !this.alreadyArmed()
        && !this.armPendingState && !this.startProofRequired && !this.held && !this.channels.has("authority")
        && w?.phase === "READY" && w.ready && this.state?.arm_gate?.ready === true
        && !["arm", "motion", "zero"].some(k => this.channels.has(k)));
    }
    arm() {
      if (!this.canArm()) {
        if (!this.alreadyArmed() && this.needsStopProof()) {
          this.startProofRequired = true;
          this.notify("ARM cần STOP ACK mới. Bấm Làm mới STOP ACK, chờ server rồi ARM riêng.");
        }
        return false;
      }
      this.releaseTouch(); this.blocked = true; this.permissionError = "";
      this.fenceTelemetry("ARM_BEGIN");
      this.armPendingState = true; this.armReconcile = null; this.armOutcomeAt = Infinity;
      this.request("arm", {confirmed: true, physical_stop_released: true,
        connection_id: this.connection, command_epoch: this.commandEpoch}, {actionBound: true});
      this.notify("Đã yêu cầu ARM; chờ trạng thái owner/MUX từ server."); return true;
    }
    motion(channel, linear, angular) {
      if (!this.connection || !Number.isInteger(this.commandEpoch)) return false;
      if (this.channels.has(channel)) return false;
      if (channel === "zero") this.lastZeroSequence = this.motionSeq + 1;
      return this.request(channel, {linear, angular, ttl_ms: 250, takeover: false,
        connection_id: this.connection, command_epoch: this.commandEpoch, sequence: ++this.motionSeq}, {actionBound: true});
    }
    press(direction, pointer) {
      if (!this.canDrive() || this.held || this.channels.has("zero") || this.channels.has("motion")) return false;
      if (!["forward", "reverse", "left", "right"].includes(direction)) return false;
      this.held = direction; this.pointer = pointer; this.notify(); return true;
    }
    releaseTouch() {
      const held = this.held; this.held = null; this.pointer = null;
      if (held) {
        this.inputGeneration++;
        this.bridge({type: "inputFence", generation: this.inputGeneration});
        if (this.connection) this.motion("zero", 0, 0);
        this.trace("TOUCH_ZERO", {sequence: this.lastZeroSequence});
      }
      this.notify();
    }
    releaseAuthority(reason, cause) {
      if (!["operator", "exit", "fault"].includes(cause?.kind) || !cause?.caller || !cause?.trigger) {
        this.trace("RELEASE_SUPPRESSED", {caller: "releaseAuthority", trigger: "UNCLASSIFIED_INTERRUPT"});
        this.pauseInput(reason); return false;
      }
      this.trace("RELEASE_INTENT", {caller: cause.caller, trigger: cause.trigger, kind: cause.kind});
      const shouldRelease = this.risk(), connection = this.connection;
      this.manageHeartbeat(false); this.leaseUntil = -Infinity;
      this.armPendingState = false; this.armReconcile = null;
      this.releaseTouch(); this.blocked = true; this.acquiring = false; this.actionEpoch++;
      this.physicalChecked = false; this.startProofRequired = false;
      if (connection) {
        // Distinct priority channels: a pending ping/acquire cannot postpone ZERO/release/close.
        this.motion("zero", 0, 0);
        if (shouldRelease) this.request("release", {action: "release", connection_id: connection, command_epoch: this.commandEpoch || 0},
          {releaseKind: cause.kind, releaseTrigger: cause.trigger, releaseCaller: cause.caller});
        this.request("close", {action: "close", connection_id: connection, sequence: ++this.pingSeq},
          {releaseKind: cause.kind, releaseTrigger: cause.trigger, releaseCaller: cause.caller});
      }
      this.releasing = shouldRelease; this.connection = ""; this.nativeRisk(false);
      this.notify(reason || "Đã yêu cầu trả quyền; chờ server xác nhận.");
    }
    emergency(nativeOnly = false) {
      this.releaseAuthority("STOP đã yêu cầu; chờ ACK/thu hồi quyền từ server.", {caller: "emergency", trigger: "OPERATOR_STOP", kind: "operator"});
      // An explicit emergency is allowed before PIN. Native button has its own Web component.
      if (!nativeOnly) this.request("stop", {});
      this.notify();
    }
    interrupt(reason, cause) {
      if (cause) this.releaseAuthority(reason, cause);
      else this.pauseInput(reason || "Gián đoạn input: ZERO, không tự chạy lại; quyền theo server.");
    }
    setInputFocus(value) {
      this.inputFocused = !!value;
      if (!value) this.pauseInput("Input mất focus: ZERO, chờ thao tác mới; phiên theo server.");
    }
    setForeground(value) {
      if (!value) this.interrupt("App vào nền: dừng và trả quyền; cần thao tác mới.", {caller: "setForeground", trigger: "APP_HIDDEN", kind: "exit"});
      this.foreground = !!value; this.lastTick = -Infinity; this.notify();
    }
    setTab(tab) {
      if (!["robot", "drive", "map", "nav", "settings"].includes(tab) || tab === this.tab) return;
      if (this.tab === "drive" || this.risk()) this.interrupt("Đổi tab: dừng và trả quyền.", {caller: "setTab", trigger: "OPERATOR_TAB_EXIT", kind: "exit"});
      this.tab = tab; if (tab === "map" && this.connected) this.loadMap(); this.notify();
    }
    changeSpeed(step) { this.releaseTouch(); this.speed = Math.round(Math.max(.02, Math.min(.10, this.speed + step)) * 100) / 100; this.notify(); }
    loadMap() { if (this.connected && this.online) { this.mapError = ""; this.request("meta"); } }
    fail(p, code, data) {
      const detail = data?.detail ?? data, errorCode = typeof detail === "object" ? detail?.code || "HTTP_" + code : "HTTP_" + code;
      const message = typeof detail === "object" ? detail?.message || detail?.hint || errorCode : String(detail || errorCode);
      if (p.channel === "meta") { this.meta = null; this.mapError = message; this.notify(); return; }
      if (["stop", "release", "close", "logout"].includes(p.channel)) {
        this.notify("Yêu cầu dừng/trả quyền chưa được xác nhận: " + message + ". Lease/watchdog backend vẫn bắt buộc."); return;
      }
      this.trace("HTTP_FAILURE", {channel: p.channel, endpoint: ROUTES[p.channel], code,
        backend_code: typeof detail === "object" ? detail?.code || null : null,
        reason: errorCode, detail: message.slice(0, 400), sequence: p.body?.sequence,
        request_command_epoch: p.body?.command_epoch, request_id: p.url.split("?v34=")[1]});
      if (p.channel === "arm") {
        this.fenceTelemetry("ARM_FAILURE");
        this.armOutcomeAt = this.now();
        this.armStateAfterId = this.nextId;
        this.armReconcile = {connection: p.body?.connection_id, epoch: p.body?.command_epoch,
          action: p.action, afterId: this.nextId};
      }
      if (["motion", "zero"].includes(p.channel) && p.body?.sequence < this.lastZeroSequence) return;
      if (["motion", "zero"].includes(p.channel) && errorCode === "STALE_MOTION_SEQUENCE") {
        this.permissionError = errorCode;
        this.pauseInput("Sequence cũ đã bị chặn; ZERO, chờ dữ liệu mới và nhấn lại. Quyền theo server."); return;
      }
      if (p.channel === "motion" && errorCode === "START_PROOF_REQUIRED") {
        this.startProofRequired = true; this.permissionError = errorCode + " · " + message;
        this.pauseInput("Cần STOP ACK mới; quyền/ARM theo server. Bấm Làm mới STOP ACK rồi nhấn lại."); return;
      }
      if (["motion", "zero"].includes(p.channel) && (code === 0 || code >= 500)) {
        this.pauseInput("Phản hồi motion/ZERO chưa xác nhận; ngừng input, chờ server. Không suy thành mất quyền."); return;
      }
      if (["status", "state", "caps"].includes(p.channel) && (code === 0 || code >= 500)) {
        this.apiError = "Telemetry chưa mới: " + message;
        if (this.held) this.pauseInput(this.apiError);
        if (this.now() - this.transportAt > 1400) this.online = false;
        this.notify(); return;
      }
      // A generic HTTP error is not proof that the owner/ARM was revoked.
      // Keep its reason visible, clear input, and read actual authority again.
      if (this.isOwned() && code !== 401 && code !== 403 && !REVOKE_ERRORS.has(errorCode)) {
        this.permissionError = p.channel.toUpperCase() + " · HTTP " + code + " · " + message;
        this.pauseInput(p.channel === "arm" ? "ARM chưa được xác nhận; giữ input khóa, đọc owner/ARM và STOP ACK mới từ server."
          : "Request bị từ chối: " + errorCode + "; ZERO, chờ trạng thái server.");
        this.stateAt = -Infinity; this.request("state"); return;
      }
      if (["status", "caps"].includes(p.channel) || code === 0) {
        if (p.channel !== "auth") { this.online = false; this.apiError = "API: " + message; }
      } else {
        this.permissionError = errorCode + " · " + message;
      }
      if (p.channel === "auth") this.pinMessage = "PIN bị từ chối: " + message;
      if (this.risk() || this.connection) this.releaseAuthority("Quyền bị khóa: " + message + ". Không gửi lại vận tốc.",
        {caller: "fail." + p.channel, trigger: errorCode, kind: "fault"});
      this.blocked = true;
      if (code === 401) { this.token = ""; this.pinMessage = "PIN hết hạn hoặc không hợp lệ; cần đăng nhập lại."; }
      if ([404,405].includes(code) && ["link", "authority"].includes(p.channel))
        this.contract = "Backend này chưa hỗ trợ contract HTTP_APP/WEB authority. App giữ khóa; không giả phiên WEB.";
      this.notify();
    }
    dispatch(url, nativeAt, nativeTick, trip, generation) {
      const p = this.pending.get(url);
      if (!p || p.net !== this.netEpoch) return;
      this.trace("NATIVE_MOTION_DISPATCH", {request_id: url.split("?v34=")[1], sequence: p.body?.sequence,
        native_at_ms: nativeAt, native_clock_age_ms: nativeAt - nativeTick,
        native_trip_at_dispatch: trip, generation_at_dispatch: generation,
        js_to_native_ms: nativeAt - (p.wallAt || nativeAt), bridge_return_ms: Date.now() - nativeAt});
    }
    response(url, code, raw, nativeAt, nativeTick) {
      const p = this.pending.get(url); if (!p) return;
      this.pending.delete(url); if (this.channels.get(p.channel) === url) this.channels.delete(p.channel);
      if (p.net !== this.netEpoch || ((p.actionBound || p.channel === "state") && p.action !== this.actionEpoch)
        || (["state"].includes(p.channel) && p.token !== this.token)) return;
      if (["state", "status"].includes(p.channel) && (p.telemetryGeneration !== this.telemetryGeneration
        || p.connection !== this.connection || p.token !== this.token || p.action !== this.actionEpoch)) {
        this.trace("OLD_TELEMETRY_IGNORED", {channel: p.channel, request_id: p.url.split("?v34=")[1],
          request_generation: p.telemetryGeneration, reason: "LIFECYCLE_FENCE"});
        if (p.channel === "state") this.lastState = -Infinity; else this.lastStatus = -Infinity;
        return;
      }
      if (["motion", "zero"].includes(p.channel) && (p.body?.connection_id !== this.connection || p.body?.command_epoch !== this.commandEpoch)) {
        this.trace("OLD_MOTION_REPLY_IGNORED", {code, channel: p.channel, sequence: p.body?.sequence}); return;
      }
      // A delayed response for an older nonzero overtaken by ZERO is irrelevant
      // to owner/ARM, including backend's correct STALE_MOTION_SEQUENCE rejection.
      if (p.channel === "motion" && (p.body?.sequence < this.lastZeroSequence || p.inputGeneration !== this.inputGeneration)) {
        this.trace("OLD_MOTION_REPLY_IGNORED", {code, sequence: p.body?.sequence}); return;
      }
      if (code > 0) { this.transportAt = this.now(); this.online = true; }
      let data; try { data = typeof raw === "string" ? JSON.parse(raw) : raw; }
      catch (_) { this.fail(p, 0, {detail: "JSON không hợp lệ"}); return; }
      if (["arm", "authority", "motion", "zero"].includes(p.channel)) this.trace("HTTP_RESULT", {
        channel: p.channel, endpoint: ROUTES[p.channel], code, sequence: p.body?.sequence,
        callback_latency_ms: this.now() - p.at, clock_age_ms: this.now() - this.lastTick,
        native_reply_wall_ms: nativeAt, native_reply_clock_age_ms: nativeAt - nativeTick,
        native_to_js_ms: finite(nativeAt) ? Date.now() - nativeAt : undefined,
        request_id: p.url.split("?v34=")[1], request_command_epoch: p.body?.command_epoch});
      // Late success cannot revive motion, authorization or a PIN after its request budget.
      if (this.now() - p.at > p.timeout) {
        if (p.channel === "motion") { this.pauseInput("Phản hồi vận tốc quá hạn; đã ZERO, nhấn lại sau khi dữ liệu mới."); return; }
        if (!["zero", "release", "close", "stop", "logout"].includes(p.channel)) {
          this.fail(p, 0, {detail: "Phản hồi quá hạn"}); return;
        }
      }
      if (!(code >= 200 && code < 300)) { this.fail(p, code, data); return; }
      if (p.channel === "status") {
        if (!data || typeof data.ros_ready !== "boolean" || !data.control) { this.fail(p, 0, {detail: "Status sai schema"}); return; }
        if (this.status?.backend_id && this.status.backend_id !== data.backend_id) {
          this.releaseAuthority("Backend đã đổi phiên; đăng nhập PIN và nhận quyền lại.", {caller: "response.status", trigger: "BACKEND_CHANGED", kind: "fault"}); this.token = ""; this.state = null;
          this.commandEpoch = null; this.stateAt = -Infinity;
        }
        if (this.status?.backend_id === data.backend_id && Number.isInteger(this.commandEpoch)
          && data.control.command_epoch < this.commandEpoch) {
          this.trace("OLD_TELEMETRY_IGNORED", {channel: "status", reason: "OLDER_COMMAND_EPOCH",
            request_id: p.url.split("?v34=")[1], response_epoch: data.control.command_epoch});
          this.lastStatus = -Infinity; return;
        }
        this.status = data; this.statusAt = this.now(); this.online = true; this.apiError = "";
      } else if (p.channel === "state") {
        if (!data || typeof data.session_valid !== "boolean" || !Number.isInteger(data.command_epoch)) { this.fail(p, 0, {detail: "Control state sai schema"}); return; }
        if (Number.isInteger(this.commandEpoch) && data.command_epoch < this.commandEpoch) return;
        const wasOwned = this.isOwned();
        if (this.connection && data.command_epoch !== this.commandEpoch) this.releaseTouch();
        this.state = data; this.stateAt = this.now(); this.commandEpoch = data.command_epoch;
        const w = data.web_authority;
        if (this.armPendingState && !this.channels.has("arm") && p.at >= this.armOutcomeAt
          && Number(p.url.split("-").pop()) > this.armStateAfterId) {
          this.armPendingState = false;
          const bound = this.armReconcile;
          this.armReconcile = null;
          if (bound && bound.connection === this.connection && bound.epoch === data.command_epoch && bound.action === this.actionEpoch
            && data.session_valid === true && data.arm_owned === true && data.armed === true
            && data.connection_id === this.connection && w?.connection_id === this.connection
            && w.owned === true && w.phase === "READY" && w.ready === true && w.armed === true) {
            this.blocked = false; this.permissionError = "";
            this.notify("Server xác nhận vẫn giữ owner/ARM; nhấn input mới. Không gửi lại ARM hoặc vận tốc cũ.");
          }
        }
        if (w?.reason && (w.owned === true || w.phase === "NONE")) {
          this.permissionError = w.reason;
          this.trace("BACKEND_AUTHORITY_REASON", {reason: w.reason});
        }
        if (this.connection && w?.connection_id === this.connection && w.heartbeat_authenticated === true && finite(w.heartbeat_age_sec))
          this.leaseUntil = Math.max(this.leaseUntil, p.at + 500 - w.heartbeat_age_sec * 1000);
        if (this.connection && w?.owned === true && ["RELEASING", "WAIT_REVOKE"].includes(w.phase)) {
          this.permissionError = w.reason || "BACKEND_REVOKED";
          this.releaseAuthority("Backend đã revoke: " + this.permissionError, {caller: "response.state", trigger: this.permissionError, kind: "fault"});
        }
        if (this.token && !data.session_valid) { this.releaseAuthority("Phiên PIN đã hết hạn.", {caller: "response.state", trigger: "PIN_EXPIRED", kind: "fault"}); this.token = ""; this.pinMessage = "PIN đã hết hạn."; }
        if (data.web_authority?.phase === "NONE" || data.web_authority?.owned === false) this.releasing = false;
        if (this.isOwned() && data.web_authority?.phase === "READY") this.acquiring = false;
        if (wasOwned && !this.isOwned() && this.connection) this.releaseAuthority("Server đã thu hồi quyền: " + (data.web_authority?.reason || data.reason || "OWNER_LOST") + "; không tự nhận lại.",
          {caller: "response.state", trigger: data.web_authority?.reason || "OWNER_LOST", kind: "fault"});
      } else if (p.channel === "caps") {
        this.caps = data; this.contract = "HTTP_APP: mở/ping/đóng /control/connection; nhận/trả quyền /control/web_authority. Nguồn WEB, không có nguồn MIT riêng.";
      } else if (p.channel === "auth") {
        if (typeof data.token !== "string" || !data.token) { this.fail(p, 401, {detail: "API không trả token PIN"}); return; }
        this.token = data.token; this.pinMessage = "PIN hợp lệ; chưa nhận quyền và chưa ARM.";
        this.request("state"); this.lastState = this.now();
      } else if (p.channel === "link" && p.kind === "open") {
        if (typeof data.connection_id !== "string" || !data.connection_id || !Number.isInteger(data.command_epoch)) {
          this.fail(p, 0, {detail: "API không trả connection_id/epoch"}); return;
        }
        this.fenceTelemetry("CONNECTION_OPENED");
        this.connection = data.connection_id; this.commandEpoch = data.command_epoch;
        this.motionSeq = this.pingSeq = 0; this.lastZeroSequence = -1;
        this.leaseUntil = p.at + 500; this.manageHeartbeat(true);
        this.request("authority", {action: "acquire", connection_id: this.connection, command_epoch: this.commandEpoch,
          command_profile: PROFILE}, {kind: "acquire", actionBound: true});
      } else if (p.channel === "authority") {
        this.fenceTelemetry("AUTHORITY_" + p.kind.toUpperCase() + "_REPLIED");
        this.permissionError = "";
        if (p.kind === "prepare") {
          this.startProofRequired = false;
          this.blocked = data.requires_arm !== false;
          this.stateAt = -Infinity; this.request("state"); this.lastState = this.now();
          this.notify(data.requires_arm === false ? "STOP ACK mới; quyền/ARM giữ theo server. Nhấn lái lại." : "STOP ACK đã trả lời; bấm ARM riêng và nhấn lái lại.");
        }
        else this.notify("Đang chờ server cấp quyền. Khi READY, kiểm tra vật lý rồi bấm ARM riêng.");
      } else if (p.channel === "arm") {
        this.fenceTelemetry("ARM_REPLIED");
        // HTTP alone cannot set armed. Require fresh, token/connection-bound state afterwards.
        this.armOutcomeAt = this.now();
        this.armStateAfterId = this.nextId;
        this.blocked = false; this.stateAt = -Infinity; this.request("state"); this.lastState = this.now();
        this.notify("Chờ server xác nhận ARM/owner; chưa phát vận tốc.");
      } else if (p.channel === "meta") {
        if (!data || ![data.width, data.height, data.resolution, data.origin_x, data.origin_y, data.origin_yaw].every(finite)
          || data.width <= 0 || data.height <= 0 || data.resolution <= 0 || typeof data.backend_id !== "string" || !Number.isInteger(data.revision)) {
          this.meta = null; this.mapError = "Metadata map không hợp lệ.";
        } else this.meta = data;
      } else if (p.channel === "stop") this.notify("API đã nhận STOP; xem STOP ACK trong ROBOT. Không tự ARM lại.");
      if (this.held && !this.canDrive()) {
        this.trace("DRIVE_GATE_CLOSED", {caller: "response." + p.channel,
          trigger: "FRESH_RESPONSE_BLOCKED_INPUT", request_id: p.url.split("?v34=")[1]});
        this.releaseTouch();
      }
      // The single in-flight motion has completed. Waiting for the next 100ms
      // Clock here adds avoidable latency (e.g. 210ms RTT -> 300ms input gap).
      // Continue only the still-held, fresh, same-generation input, never a
      // stored body/retry. All epoch, ZERO, trip and timeout fences above apply.
      if (p.channel === "motion") this.pumpMotion();
      this.notify();
    }
    pumpMotion() {
      if (!this.held || !this.canDrive() || this.channels.has("motion") || this.channels.has("zero")
        || this.now() - this.lastMotionAt < 100) return false;
      const l = this.limits(); let linear = 0, angular = 0;
      if (this.held === "forward") linear = Math.min(this.speed, l.forward);
      if (this.held === "reverse") linear = -Math.min(this.speed, l.reverse);
      if (this.held === "left") angular = l.angular;
      if (this.held === "right") angular = -l.angular;
      if (!this.motion("motion", linear, angular)) return false;
      this.lastMotionAt = this.now();
      return true;
    }
    failure(url, reason) { this.response(url, 0, {detail: reason || "HTTP timeout"}); }
    tick(trip, issuedAt) {
      const now = this.now(), gap = now - this.lastTick;
      if (trip !== undefined && trip !== this.nativeTrip) {
        this.nativeTrip = trip; this.pauseInput("Native watchdog đã dừng input cũ; quyền/ARM theo server. Chờ dữ liệu mới và nhấn lại.");
      }
      // RunJavaScript callbacks can queue behind a busy renderer. Never emit a
      // motion from an old Clock callback just because it arrived now.
      if (issuedAt !== undefined && (!finite(issuedAt) || Date.now() - issuedAt > 230 || Date.now() < issuedAt)) {
        if (this.held) this.pauseInput("Clock đến trễ; ZERO, không phát lại input."); return;
      }
      if (finite(this.lastTick) && (gap > 260 || gap < 0)) this.pauseInput("Clock gián đoạn: đã ZERO, quyền/ARM theo server; nhấn lại khi dữ liệu mới.");
      this.lastTick = now;
      for (const p of [...this.pending.values()]) if (!p.timedOut && now - p.at > p.timeout) {
        // Keep the native Web channel occupied until its real GotText/TimedOut.
        // A JS budget expiring is not cancellation of the in-flight HTTP call.
        p.timedOut = true; this.fail(p, 0, {detail: "Quá hạn " + p.channel});
      }
      if (!this.foreground || !this.connected) { this.notify(); return; }
      if (this.acquiring && now - this.acquiredAt > 6000) this.releaseAuthority("Nhận quyền quá hạn; không tự thử lại.", {caller: "tick", trigger: "ACQUIRE_TIMEOUT", kind: "fault"});
      if (this.connection && now > this.leaseUntil) {
        this.permissionError = "HTTP_APP_HEARTBEAT_UNCONFIRMED";
        // The renderer's cached confirmation is not backend revocation. Native
        // heartbeat continues; canDrive remains false until a fresh proof. Real
        // expiry/revoke is enforced by the unchanged backend and state/HTTP reply.
        if (this.held) this.pauseInput("Xác nhận heartbeat đến JS đã cũ: ZERO, chờ server; không tự trả owner.");
      }
      if (this.held && !this.canDrive()) this.pauseInput("Dữ liệu/input không còn mới: ZERO; quyền/ARM theo server.");
      // HTTP_APP heartbeat is sent by native Blocks, independent of this renderer.
      this.pumpMotion();
      if (now - this.lastState >= 250 && !this.channels.has("state")) { this.lastState = now; this.request("state"); }
      if (now - this.lastStatus >= 600 && !this.channels.has("status")) { this.lastStatus = now; this.request("status"); }
      this.notify();
    }
  }
  const api = {Controller, DEFAULT_API, PROFILE, ROUTES, apiURL, finite};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.TotetControl = api;
})(globalThis);
