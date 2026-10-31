"use strict";
(function () {
  const $ = id => document.getElementById(id), finite = TotetControl.finite;
  let nativeReady = false, mapImage = null, imageKey = "", imageLoaded = false, noticeUntil = 0, lastNotice = "";
  let pointerId = null, pointerButton = null, uiError = "", cancelClickUntil = 0;
  function bridge(message) {
    if (window.AppInventor?.setWebViewString) {
      nativeReady = true; window.AppInventor.setWebViewString(JSON.stringify(message));
    } else if (message.type === "request") {
      // A browser opened without the MIT bridge is a preview, never an HTTP client.
      uiError = "Chế độ xem giao diện: chưa có MIT native bridge.";
    }
  }
  let paintPending = false, paintedTheme = null, paintedTab = null, telemetryView = [];
  function scheduleRender() {
    if (paintPending) return;
    paintPending = true;
    requestAnimationFrame(() => { paintPending = false; render(); });
  }
  const c = new TotetControl.Controller(bridge, () => performance.now(), scheduleRender);
  const prop = (e, key, value) => { if (e[key] !== value) e[key] = value; };
  const text = (id, value) => { const e = $(id); if (e && e.textContent !== String(value)) e.textContent = String(value); };
  function toast(message) { lastNotice = message; noticeUntil = performance.now() + 4500; text("notice", message); $("notice").hidden = false; }
  function safe(action) { try { action(); } catch (e) { toast(e.message || "Thao tác không hợp lệ."); } }
  function displayHealth(value, available) {
    if (!available) return ["CHƯA BIẾT", ""];
    if (value === true || value === "OK" || value === "PASS") return ["SẴN SÀNG", "good"];
    if (value === false || value === "OFF" || value === "FAIL") return ["CHƯA SẴN SÀNG", "warning"];
    return [value == null ? "CHƯA BIẾT" : String(value), ""];
  }
  const rows = ["ROS", "MUX", "Nguồn", "Owner", "ARM", "STOP ACK", "LiDAR", "IMU", "Encoder", "Odometry", "Map", "Nav2"];
  $("healthRows").replaceChildren(...rows.map((label, i) => {
    const row = document.createElement("div"); row.className = "health-row";
    const title = document.createElement("span"); title.textContent = label;
    const status = document.createElement("span"); status.id = "health-" + i; status.className = "health-status";
    const dot = document.createElement("i"), value = document.createElement("span"); value.textContent = "CHƯA BIẾT";
    status.append(dot, value); row.append(title, status); return row;
  }));
  const detailNodes = Array.from({length: 8}, () => [document.createElement("dt"), document.createElement("dd")]);
  $("authorityDetails").append(...detailNodes.flat());
  function row(i, value) { const e = $("health-" + i); prop(e, "className", "health-status " + value[1]); prop(e.lastElementChild, "textContent", value[0]); }
  function clearPointer(cancelled = true) {
    const button = pointerButton, id = pointerId;
    pointerButton = null; pointerId = null;
    if (button) {
      if (cancelled) cancelClickUntil = performance.now() + 450;
      button.classList.remove("pressed");
      try { if (button.hasPointerCapture(id)) button.releasePointerCapture(id); } catch (_) { /* already cancelled */ }
    }
  }
  function releasePointer(cancelled = true, trigger = "POINTER_INTERRUPT") {
    if (pointerId !== null || c.held) c.trace("POINTER_END", {caller: "ui.dpad", trigger,
      pointer_id: pointerId, cancelled, clock_age_ms: c.now() - c.lastTick});
    clearPointer(cancelled); c.releaseTouch();
  }
  function stop() { clearPointer(); c.emergency(); toast("STOP đã yêu cầu. Chờ server xác nhận ACK; không tự chạy lại."); }
  function render() {
    const freshStatus = c.online && c.connected && c.now() - c.statusAt <= 1400;
    const freshState = c.connected && c.now() - c.stateAt <= 900;
    const s = freshStatus ? c.status : null, st = freshState ? c.state : null;
    const mux = s?.control?.command_mux, w = st?.web_authority, ready = c.canDrive(), owned = c.isOwned() && freshState;
    const grantReady = owned && w?.phase === "READY" && w.ready === true;
    const releasingView = c.releasing || (owned && ["RELEASING", "WAIT_REVOKE"].includes(w?.phase));
    if (paintedTheme !== c.theme) {
      paintedTheme = c.theme;
      document.documentElement.dataset.theme = c.theme;
      $("themeIcon").setAttribute("href", c.theme === "dark" ? "#i-sun" : "#i-moon");
      for (const button of document.querySelectorAll("[data-theme-choice]")) {
        button.classList.toggle("selected", button.dataset.themeChoice === c.theme);
        button.setAttribute("aria-pressed", String(button.dataset.themeChoice === c.theme));
      }
    }
    if (paintedTab !== c.tab) {
      paintedTab = c.tab;
      for (const tab of document.querySelectorAll("[data-tab]")) {
        const active = tab.dataset.tab === c.tab; tab.classList.toggle("active", active);
        if (active) tab.setAttribute("aria-current", "page"); else tab.removeAttribute("aria-current");
      }
      for (const page of document.querySelectorAll(".page")) page.hidden = page.id !== "page-" + c.tab;
    }
    $("httpBadge").className = "badge " + (freshStatus ? "good" : "muted");
    // Rebuild only this tiny badge; telemetry and API text always use textContent.
    $("httpBadge").lastChild.textContent = freshStatus ? "HTTP OK" : c.connected ? c.online ? "CHỜ TELEMETRY" : "MẤT KẾT NỐI" : "OFFLINE";
    text("apiDetail", c.apiError || (freshStatus ? "HTTP OK · " + c.base + " · ROS " + (s.ros_ready ? "sẵn sàng" : "chưa sẵn sàng") : c.connected ? "Đang chờ API hoặc dữ liệu đã cũ" : "HTTP chưa kết nối"));
    text("heroStatus", freshStatus ? s.ros_ready ? "API đã kết nối · ROS sẵn sàng." : "API đã kết nối · ROS chưa sẵn sàng." : "Kết nối để xem trạng thái thật.");
    text("heroConnect", c.connected ? "Mở lái thủ công ↗" : "Kết nối robot ↗");
    text("updatedAt", freshStatus ? "Cập nhật " + (Math.max(0, c.now() - c.statusAt) / 1000).toFixed(1) + "s trước" : "Chưa có dữ liệu mới");
    text("systemSummary", s ? s.ros_ready && mux?.available ? "CÓ TELEMETRY" : "CẦN KIỂM TRA" : "CHƯA BIẾT");
    const owner = w?.owned ? (w.connection_id === c.connection ? "PHIÊN NÀY" : "PHIÊN PIN NÀY") : mux?.active_source ? "PHIÊN KHÁC" : s && mux?.available ? "KHÔNG CÓ" : "CHƯA BIẾT";
    text("pinBadge", c.token ? "PIN ĐÃ XÁC THỰC" : "CHƯA ĐĂNG NHẬP"); text("pinDetail", c.pinMessage);
    text("contractDetail", c.contract); $("selectedSpeed").firstChild.textContent = c.speed.toFixed(2) + " ";
    text("authorityTitle", releasingView ? "Đang chờ thu hồi quyền" : ready ? "Đã có quyền · Đã ARM" : grantReady ? "Đã nhận quyền · Lái đang khóa" : c.acquiring || owned ? "Đang nhận quyền" : "Chưa có quyền điều khiển");
    text("authorityHint", c.permissionError || (w?.reason ? "Server: " + w.reason : releasingView ? "Chờ server hoàn tất STOP/ACK và revoke; chưa xác nhận đã trả quyền." : ready ? "Giữ nút để lái. Nhả hoặc rời vùng nút để gửi ZERO." : grantReady && (c.startProofRequired || c.needsStopProof()) ? "STOP ACK chưa mới. Bấm Làm mới STOP ACK; chỉ ARM nếu server yêu cầu." : grantReady ? "Kiểm tra vùng thử, xác nhận và bấm ARM riêng. Thiếu STOP ACK thì làm mới." : !c.token ? "Kết nối API và đăng nhập PIN trong Cài đặt." : !s?.ros_ready || !mux?.available ? "API có thể kết nối nhưng ROS/MUX chưa sẵn sàng; không cấp vận tốc." : c.acquiring || owned ? "Chờ handshake server. Không tự ARM." : "Nhận quyền trước khi ARM; không tranh quyền Web/Pi."));
    text("driveBadge", ready ? "SẴN SÀNG" : releasingView ? "CHỜ THU HỒI" : "ĐANG KHÓA");
    $("driveBadge").className = "badge " + (ready ? "good" : "warning");
    const driveEnabled = ready || !!c.held;
    for (const button of document.querySelectorAll("[data-dir]")) {
      prop(button, "disabled", !driveEnabled); button.classList.toggle("pressed", c.held === button.dataset.dir);
    }
    if (!c.held && pointerButton) clearPointer();
    text("holdHint", c.held ? "ĐANG GIỮ · THẢ ĐỂ DỪNG" : ready ? "GIỮ NÚT ĐỂ LÁI" : "ĐIỀU KHIỂN ĐANG KHÓA");
    $("driveDot").classList.toggle("ready", ready);
    $("physicalCheck").checked = c.physicalChecked;
    $("acquire").disabled = !(c.fresh() && c.token && st?.session_valid && mux?.available && !mux.active_source && !mux.requested_source && !c.connection && !c.acquiring && !c.releasing && (!w?.phase || w.phase === "NONE"));
    $("release").disabled = !(c.connection || c.acquiring || owned);
    $("arm").disabled = !c.canArm();
    prop($("prepare"), "disabled", !c.canPrepare());
    $("slower").disabled = c.speed <= .02; $("faster").disabled = c.speed >= .10;
    $("login").disabled = !c.online || !c.connected || !!c.token || c.channels.has("auth");
    $("logout").disabled = !c.token; $("disconnect").disabled = !c.connected;
    $("connect").disabled = c.connected; $("refreshMap").disabled = !c.online || !c.connected || c.channels.has("meta");
    $("apiUrl").disabled = c.connected; $("saveApi").disabled = c.connected;
    text("gateReasons", c.permissionError || (st?.arm_gate?.reasons || []).join(" · ") || (st ? "Không có lý do chặn được API công bố." : "Chưa có trạng thái quyền mới từ API."));
    if (c.message !== lastNotice && /STOP|bị|không hợp lệ|Quyền bị|Clock|gián đoạn|Native watchdog|hết hạn/i.test(c.message)) toast(c.message);
    $("notice").hidden = performance.now() > noticeUntil;
    // Telemetry has its own dirty boundary. Motion replies / native Clock do
    // not rebuild sensor/settings rows or canvas, and never own pointer state.
    const nextView = [s, st, c.meta, c.connected, c.mapError, imageLoaded, c.tab, c.base];
    if (nextView.some((value, i) => value !== telemetryView[i])) {
      telemetryView = nextView; renderTelemetry(s, st, mux, w, owner);
    }
  }
  function renderTelemetry(s, st, mux, w, owner) {
    const battery = s?.battery, validBattery = battery?.available === true && finite(battery.percent) && finite(battery.age_sec) && battery.age_sec <= 5;
    $("batteryValue").firstChild.textContent = validBattery ? Math.round(battery.percent) : "—";
    $("batteryMeter").style.width = validBattery ? Math.max(0, Math.min(100, battery.percent)) + "%" : "0";
    text("batteryDetail", validBattery && finite(battery.voltage) ? battery.voltage.toFixed(2) + " V · INA219" : "Chưa có dữ liệu mới");
    const odoFresh = s?.odom?.available === true && finite(s.odom.age_sec) && s.odom.age_sec <= 1.5;
    const velocity = odoFresh && s?.velocity?.available === true && finite(s.velocity.linear) ? s.velocity.linear : null;
    $("velocityValue").firstChild.textContent = finite(velocity) ? velocity.toFixed(2) : "—";
    text("velocityDetail", finite(velocity) ? "Odometry · chưa nghiệm thu độ chính xác" : "Chờ odometry mới");
    text("actualSpeed", "Đo: " + (finite(velocity) ? velocity.toFixed(2) : "—") + " m/s");
    text("modeBadge", s?.mode || "CHƯA KẾT NỐI");
    const telemetry = s?.esp32?.telemetry;
    const encoderFresh = ["encoder_left", "encoder_right"].every(k => telemetry?.[k]?.available === true && finite(telemetry[k].age_sec) && telemetry[k].age_sec <= 1.5);
    const data = [displayHealth(s?.ros_ready, !!s), [mux?.available ? mux.phase || "CÓ DỮ LIỆU" : s ? "KHÔNG SẴN SÀNG" : "CHƯA BIẾT", mux?.available ? "good" : "warning"],
      [mux?.active_source || (mux?.available ? "KHÔNG CÓ" : "CHƯA BIẾT"), ""], [owner, ""],
      [s ? s.control?.armed === true ? "ĐÃ ARM" : s.control?.armed === false ? "ĐANG KHÓA" : "CHƯA BIẾT" : "CHƯA BIẾT", s?.control?.armed ? "good" : ""],
      [s?.stop_status?.confirmed === true ? "ĐÃ XÁC NHẬN" : s ? "CHƯA XÁC NHẬN" : "CHƯA BIẾT", s?.stop_status?.confirmed ? "good" : "warning"],
      displayHealth(s?.health?.lidar, !!s), displayHealth(s?.health?.imu, !!s), displayHealth(encoderFresh, !!s),
      displayHealth(s?.health?.odometry, !!s), [s?.map_state || "CHƯA BIẾT", ""], displayHealth(s?.navigation_ready, !!s)];
    data.forEach((value, i) => row(i, value));
    text("navReady", s ? s.navigation_ready === true ? "SẴN SÀNG THEO API" : "CHƯA SẴN SÀNG" : "CHƯA CÓ DỮ LIỆU");
    text("navDetail", s ? "Nav: " + (s.nav_state || "N/A") + " · Localization: " + (s.localization_state || "N/A") + ". App chỉ quan sát, chưa gửi Goal." : "Không gửi Goal, waypoint hoặc initial pose.");
    const details = [["Transport", "HTTP_APP"], ["Nguồn", w?.source || "WEB (chưa cấp)"], ["Phase", w?.phase || "NONE / chưa biết"],
      ["Owner", owner], ["Profile", w?.command_profile || "Chưa được cấp"], ["Lease ký còn", finite(w?.expires_in_sec) ? w.expires_in_sec.toFixed(1) + " s" : "—"],
      ["Idle còn", finite(w?.idle_remaining_sec) ? w.idle_remaining_sec.toFixed(1) + " s" : "—"], ["Epoch", st?.command_epoch ?? "—"]];
    details.forEach(([label, value], i) => {
      prop(detailNodes[i][0], "textContent", label); prop(detailNodes[i][1], "textContent", String(value));
    });
    drawMap(s);
  }
  function drawMap(s) {
    const meta = c.meta, pose = s?.pose;
    const validPose = pose?.available === true && pose.frame === "map" && [pose.x, pose.y, pose.yaw_deg].every(finite)
      && (pose.age_sec === undefined || (finite(pose.age_sec) && pose.age_sec <= 1.5));
    text("poseX", validPose ? pose.x.toFixed(2) : "—"); text("poseY", validPose ? pose.y.toFixed(2) : "—"); text("poseYaw", validPose ? pose.yaw_deg.toFixed(1) : "—");
    const compatible = validPose && meta && s.backend_id === meta.backend_id && s.map_revision === meta.revision;
    text("poseHint", compatible ? "Pose map mới; cùng backend/revision với ảnh." : validPose ? "Pose từ API; chưa khớp revision ảnh nên không chồng lên map." : "Chưa có pose map mới hợp lệ. Không suy diễn từ odometry.");
    if (!meta || !c.connected) {
      imageKey = ""; imageLoaded = false; mapImage = null; $("mapCanvas").hidden = true; $("mapPlaceholder").hidden = false;
      text("mapSource", "CHƯA CÓ BẢN ĐỒ"); text("mapResolution", "—");
      if (c.mapError) $("mapPlaceholder").querySelector("p").textContent = c.mapError;
      return;
    }
    const key = c.base + "/api/v1/map/image.png?r=" + encodeURIComponent(meta.revision) + "&e=" + encodeURIComponent(meta.backend_id);
    text("mapSource", meta.source === "saved" ? "BẢN ĐỒ ĐÃ LƯU" : meta.source === "live" ? "BẢN ĐỒ LIVE" : "NGUỒN: " + meta.source);
    text("mapResolution", meta.width + " × " + meta.height + " · " + meta.resolution + " m/ô");
    if (imageKey !== key) {
      imageKey = key; imageLoaded = false; mapImage = new Image(); const pendingImage = mapImage;
      mapImage.onload = () => { if (imageKey !== key || mapImage !== pendingImage) return; imageLoaded = true; render(); };
      mapImage.onerror = () => { if (imageKey !== key) return; imageLoaded = false; $("mapPlaceholder").hidden = false; $("mapCanvas").hidden = true; $("mapPlaceholder").querySelector("p").textContent = "Không tải được ảnh map hoặc revision đã đổi. Bấm tải lại."; };
      // Read-only PNG needs no token. All JSON/motion HTTP still uses native Web Blocks.
      mapImage.src = key;
    }
    $("mapPlaceholder").hidden = imageLoaded; $("mapCanvas").hidden = !imageLoaded;
    if (!imageLoaded || c.tab !== "map") return;
    const canvas = $("mapCanvas"), ctx = canvas.getContext("2d"), scale = Math.min(600 / meta.width, 600 / meta.height);
    const w = meta.width * scale, h = meta.height * scale, ox = (600 - w) / 2, oy = (600 - h) / 2;
    ctx.clearRect(0, 0, 600, 600); ctx.imageSmoothingEnabled = false; ctx.drawImage(mapImage, ox, oy, w, h);
    if (compatible) {
      const pixel = ToteCoordinates.mapToPixel(meta, pose.x, pose.y), a = -(pose.yaw_deg * Math.PI / 180 - meta.origin_yaw);
      const x = ox + pixel.x * scale, y = oy + pixel.y * scale;
      if (pixel.x < 0 || pixel.y < 0 || pixel.x >= meta.width || pixel.y >= meta.height) return;
      ctx.save(); ctx.translate(x, y); ctx.rotate(a); ctx.fillStyle = "#2677ed"; ctx.strokeStyle = "#fff"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(16, 0); ctx.lineTo(-10, -9); ctx.lineTo(-6, 0); ctx.lineTo(-10, 9); ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore();
    }
  }
  // A cancelled touch can produce a delayed compatibility click after a page has changed.
  // Consume that click before it activates an unrelated setting/ARM/login under the finger.
  document.addEventListener("click", e => {
    if (e.detail > 0 && performance.now() < cancelClickUntil && !e.target.closest("[data-tab]")) {
      e.preventDefault(); e.stopImmediatePropagation();
    }
  }, true);
  for (const button of document.querySelectorAll("[data-tab]")) button.addEventListener("click", () => { clearPointer(); c.setTab(button.dataset.tab); window.scrollTo(0, 0); });
  for (const button of document.querySelectorAll("[data-theme-choice]")) button.addEventListener("click", () => c.setTheme(button.dataset.themeChoice));
  $("themeQuick").addEventListener("click", () => c.setTheme(c.theme === "dark" ? "light" : "dark"));
  $("heroConnect").addEventListener("click", () => { if (!c.connected) c.connect(); else c.setTab("drive"); });
  $("openDrive").addEventListener("click", () => { c.setTab("drive"); window.scrollTo(0, 0); });
  $("connect").addEventListener("click", () => safe(() => { c.setAPI($("apiUrl").value); c.connect(); }));
  $("saveApi").addEventListener("click", () => safe(() => { c.setAPI($("apiUrl").value); toast("Đã lưu địa chỉ bằng TinyDB."); }));
  $("disconnect").addEventListener("click", () => { clearPointer(); c.disconnect(); });
  $("login").addEventListener("click", () => { const pin = $("pin").value; $("pin").value = ""; c.login(pin); });
  $("pin").addEventListener("keydown", e => { if (e.key === "Enter") $("login").click(); });
  $("logout").addEventListener("click", () => { clearPointer(); c.logout(); });
  $("acquire").addEventListener("click", () => c.acquire()); $("release").addEventListener("click", () => { clearPointer(); c.releaseAuthority(undefined, {caller: "ui.release", trigger: "OPERATOR_RELEASE", kind: "operator"}); });
  $("physicalCheck").addEventListener("change", () => { const checked = $("physicalCheck").checked; c.releaseTouch(); c.physicalChecked = checked; if (!checked && c.isOwned()) c.releaseAuthority("Đã bỏ xác nhận vật lý: trả quyền.", {caller: "ui.physicalCheck", trigger: "OPERATOR_UNCHECK_PHYSICAL", kind: "operator"}); c.notify(); });
  $("prepare").addEventListener("click", e => {
    c.trace("UI_PREPARE_CLICK", {caller: "ui.prepare", trigger: e.type, trusted: e.isTrusted,
      pointer_active: pointerId !== null, accepted: c.canPrepare()});
    c.prepare();
  }); $("arm").addEventListener("click", () => c.arm());
  $("slower").addEventListener("click", () => { clearPointer(); c.changeSpeed(-.02); }); $("faster").addEventListener("click", () => { clearPointer(); c.changeSpeed(.02); });
  $("padStop").addEventListener("pointerdown", e => { e.preventDefault(); stop(); });
  $("padStop").addEventListener("click", e => { if (e.detail === 0) stop(); });
  $("refreshMap").addEventListener("click", () => { imageKey = ""; c.loadMap(); });
  for (const button of document.querySelectorAll("[data-dir]")) {
    button.addEventListener("pointerdown", e => {
      e.preventDefault();
      c.trace("POINTER_DOWN", {caller: "ui.dpad", trigger: e.type, direction: button.dataset.dir,
        pointer_id: e.pointerId, trusted: e.isTrusted, clock_age_ms: c.now() - c.lastTick});
      if (e.isTrusted && !document.hidden) c.setInputFocus(true);
      if (pointerId !== null || !e.isPrimary || (e.pointerType === "mouse" && e.button !== 0)) { releasePointer(); return; }
      if (c.press(button.dataset.dir, e.pointerId)) { pointerId = e.pointerId; pointerButton = button; button.setPointerCapture(e.pointerId); }
    });
    button.addEventListener("pointermove", e => {
      if (e.pointerId !== pointerId) return;
      const r = button.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) releasePointer(true, e.type);
    });
    button.addEventListener("pointerleave", e => { if (e.pointerId === pointerId) releasePointer(true, e.type); });
    button.addEventListener("lostpointercapture", e => { if (e.pointerId === pointerId) releasePointer(true, e.type); });
    button.addEventListener("contextmenu", e => { e.preventDefault(); releasePointer(true, e.type); });
  }
  window.addEventListener("pointerup", e => { if (e.pointerId === pointerId) releasePointer(false, e.type); });
  window.addEventListener("pointercancel", e => releasePointer(true, e.type));
  document.addEventListener("pointerdown", e => { if (pointerId !== null && e.pointerId !== pointerId) releasePointer(true, e.type); }, true);
  // WebViewer focus can move to a native control without Activity background.
  // Blur stops input; only hidden/pagehide/Back proves a lifecycle exit.
  window.addEventListener("blur", () => { clearPointer(); c.setInputFocus(false); });
  window.addEventListener("focus", () => { c.setInputFocus(true); c.setForeground(!document.hidden); });
  document.addEventListener("visibilitychange", () => { clearPointer(); c.setForeground(!document.hidden); });
  window.addEventListener("pagehide", () => { clearPointer(); c.setForeground(false); });
  window.addEventListener("offline", () => { clearPointer(); c.online = false; c.interrupt("Mất mạng: ngừng lệnh, gửi ZERO/trả quyền nếu còn đường truyền.", {caller: "window.offline", trigger: "NETWORK_OFFLINE", kind: "fault"}); });
  window.addEventListener("error", e => {
    clearPointer();
    if (e instanceof ErrorEvent) c.interrupt("Lỗi thực thi giao diện: điều khiển đã khóa.", {caller: "window.error", trigger: "JS_RUNTIME_ERROR", kind: "fault"});
    else c.pauseInput("Tài nguyên giao diện lỗi: ZERO, chờ dữ liệu mới.");
  });
  window.TotetNative = {
    restore(raw) { c.restore(raw); $("apiUrl").value = c.base; },
    tick(trip, issuedAt) { c.tick(trip, issuedAt); },
    pause(trip, issuedAt) {
      clearPointer(); c.nativeTrip = trip;
      c.pauseInput("Native watchdog dừng input cũ; quyền/ARM theo server. Chờ dữ liệu mới và nhấn lại.");
    },
    dispatch(...args) { c.dispatch(...args); },
    heartbeat(connection, code, raw, sentWall) { c.heartbeat(connection, code, raw, sentWall); }, response(...args) { c.response(...args); }, failure(url, reason) { c.failure(url, reason); },
    heartbeatExpired(connection, trip, at) { clearPointer(); c.heartbeatExpired(connection, trip, at); },
    interrupt(trigger, trip) {
      clearPointer();
      if (Number.isInteger(trip)) c.nativeTrip = trip;
      c.interrupt("Native interruption: " + trigger, trigger === "BACK_PRESSED" ? {caller: "native.Trip", trigger, kind: "exit"}
        : trigger === "NATIVE_RUNTIME_ERROR" ? {caller: "native.Trip", trigger, kind: "fault"} : undefined);
    },
    releaseTrace(data) { c.trace("RELEASE_NATIVE_DISPATCH", {caller: data.caller, trigger: data.trigger, kind: data.kind,
      native_at_ms: data.at_ms, native_trip_at_dispatch: data.nativeTrip, connection_at_dispatch: data.connection_id,
      generation_at_dispatch: data.generation, phase_at_dispatch: data.phase}); },
    emergency() { clearPointer(); c.emergency(true); },
    nativeStopReply(code) { toast("STOP native HTTP " + code + "; chờ trạng thái ACK từ backend."); },
    back() { clearPointer(); c.interrupt("Phím Back: dừng và trả quyền.", {caller: "native.back", trigger: "BACK_PRESSED", kind: "exit"}); c.setTab("robot"); window.scrollTo(0, 0); },
    nativeError() { clearPointer(); c.interrupt("Lỗi native: điều khiển khóa, chờ backend hết lease.", {caller: "native.error", trigger: "NATIVE_RUNTIME_ERROR", kind: "fault"}); }
  };
  // Read-only debug handle helps execute the actual controller in isolated browser fixtures.
  window.TotetApp = {controller: c, render, get nativeReady() { return nativeReady; }};
  render(); bridge({type: "restore"});
  if (!nativeReady) { text("apiDetail", uiError || "Preview · chưa có native bridge MIT"); }
})();
