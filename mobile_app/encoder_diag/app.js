'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const fmt = (value, digits = 0) => value === null || value === undefined || !Number.isFinite(Number(value)) ? '—' : Number(value).toLocaleString('en-US', {maximumFractionDigits: digits, minimumFractionDigits: digits});
  let ws, client = null, seq = 0, state = null, held = false, connected = false, lastPacket = 0, lease = null;
  let selected = {linear: 0.05, angular: 0}, runTimer = null, lastEvents = '', reconnect = null, pressPending = false;
  let chartData = [], baseline = {left: null, right: null}, lastSession = null, noticeUntil = 0;
  const metricKeys = [['delta', 'DELTA / SAMPLE'], ['ticks_s', 'DELTA/S · TICKS/S', 1], ['rpm', 'RPM', 2], ['pwm', 'PWM'], ['direction', 'RAW DIRECTION'], ['min', 'MIN'], ['max', 'MAX'], ['span', 'SPAN'], ['changes', 'NONZERO DELTAS'], ['max_positive', 'MAX POSITIVE STEP'], ['max_negative', 'MAX NEGATIVE STEP'], ['discontinuities', 'DISCONTINUITIES'], ['reversals', 'RAW REVERSALS']];
  function metrics(id, entries) {
    const dl = $(id);
    if (dl.children.length !== entries.length) {
      dl.replaceChildren(...entries.map(([label]) => {
        const div = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd');
        dt.textContent = label; div.append(dt, dd); return div;
      }));
    }
    entries.forEach(([label, value], i) => {
      dl.children[i].firstChild.textContent = label;
      dl.children[i].lastChild.textContent = value === null || value === undefined ? '—' : String(value);
    });
  }
  function note(text) { $('notice').textContent = text; noticeUntil = performance.now() + 4000; }
  function send(action, payload = {}) {
    if (!connected || !ws || ws.readyState !== WebSocket.OPEN) return false;
    ws.send(JSON.stringify({action, seq: ++seq, lease, ...payload})); return true;
  }
  function localLock() {
    held = false; pressPending = false; clearTimeout(runTimer); $('deadman').classList.remove('held');
    $('deadman').disabled = true; $('bench').checked = false; $('confirm').checked = false;
  }
  function canDrive() {
    return connected && state && performance.now() - lastPacket < 350 && state.safety.bench && state.safety.confirmed && state.safety.owner === client && !state.safety.gate && $('bench').checked && $('confirm').checked;
  }
  function release() {
    const wasHeld = held;
    held = false; pressPending = false; clearTimeout(runTimer); $('deadman').classList.remove('held');
    if (wasHeld) send('release');
  }
  function press() {
    if (held || !canDrive() || (!selected.linear && !selected.angular)) return;
    held = true; pressPending = true; $('deadman').classList.add('held');
    send('heartbeat', {held: true}); send('press', selected);
    runTimer = setTimeout(() => { send('stop'); release(); note('MAX RUN 5 s — ZERO; phải nhả và giữ lại DEADMAN.'); }, 5000);
  }
  function selection(linear, angular = 0) {
    release(); selected = {linear, angular};
    $('selectedCommand').textContent = `${linear >= 0 ? '+' : ''}${linear.toFixed(3)} m/s · ${angular.toFixed(2)} rad/s`;
    document.querySelectorAll('[data-linear],[data-angular]').forEach(b => b.classList.toggle('selected', b.dataset.linear !== undefined ? Number(b.dataset.linear) === linear && !angular : Number(b.dataset.angular) === angular && !linear));
  }
  function armChange() {
    release();
    if ($('bench').checked && $('confirm').checked) send('arm', {bench: true, confirmed: true});
    else send('disarm');
  }
  $('bench').addEventListener('change', armChange); $('confirm').addEventListener('change', armChange);
  document.querySelectorAll('[data-linear]').forEach(b => b.addEventListener('click', () => {
    const speed = Number(b.dataset.linear); $('speed').value = Math.abs(speed); $('direction').value = speed < 0 ? '-1' : '1';
    $('speedValue').textContent = `${Math.abs(speed).toFixed(3)} m/s`; selection(speed);
  }));
  document.querySelectorAll('[data-angular]').forEach(b => b.addEventListener('click', () => selection(0, Number(b.dataset.angular))));
  function slide() { $('speedValue').textContent = `${Number($('speed').value).toFixed(3)} m/s`; selection(Number($('speed').value) * Number($('direction').value)); }
  $('speed').addEventListener('input', slide); $('direction').addEventListener('change', slide);
  $('deadman').addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    event.preventDefault(); $('deadman').setPointerCapture(event.pointerId); press();
  });
  $('deadman').addEventListener('pointerup', release);
  $('deadman').addEventListener('pointercancel', release);
  $('deadman').addEventListener('lostpointercapture', release);
  $('deadman').addEventListener('keydown', event => {
    if (event.code === 'Space' || event.code === 'Enter') { event.preventDefault(); if (!event.repeat) press(); }
  });
  $('deadman').addEventListener('keyup', event => { if (event.code === 'Space' || event.code === 'Enter') release(); });
  $('deadman').addEventListener('blur', release);
  $('stop').addEventListener('click', () => { send('stop'); release(); });
  $('stationary30').addEventListener('click', () => send('stationary', {seconds: 30}));
  $('stationary60').addEventListener('click', () => send('stationary', {seconds: 60}));
  $('recordStart').addEventListener('click', () => send('record_start'));
  $('recordStop').addEventListener('click', () => send('record_stop'));
  $('clear').addEventListener('click', () => { if (send('clear')) { chartData = []; baseline = {left: null, right: null}; } });
  $('copyStart').addEventListener('click', async () => {
    const command = 'cd /home/nhomtote/robot_ws && source ./agv_env.sh && ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py';
    try { await navigator.clipboard.writeText(command); note('Đã copy lệnh; chỉ chạy trong terminal khi operator xác nhận bridge chưa chạy.'); }
    catch { note(command); }
  });
  window.addEventListener('blur', release);
  function leave() { release(); send('disarm'); localLock(); if (ws) ws.close(); }
  window.addEventListener('pagehide', leave);
  document.addEventListener('visibilitychange', () => { if (document.hidden) { release(); send('disarm'); localLock(); } });

  function render(packet) {
    const wasArmed = state?.safety.bench && state?.safety.owner === client;
    state = packet; lease = packet.lease_id; lastPacket = performance.now();
    $('bridgeStatus').textContent = packet.wheels.left.available && packet.wheels.right.available ? 'BRIDGE ONLINE' : 'BRIDGE OFFLINE';
    const own = packet.safety.owner === client;
    if (wasArmed && !packet.safety.bench) { $('bench').checked = false; $('confirm').checked = false; }
    if (packet.safety.deadman) pressPending = false;
    if (held && (packet.safety.gate || !own || (!packet.safety.deadman && !pressPending))) release();
    $('motorLock').textContent = packet.safety.bench ? (own ? 'BENCH ARMED' : 'OTHER OPERATOR') : 'MOTOR LOCKED';
    $('motorLock').className = `badge ${packet.safety.bench ? 'warning' : ''}`;
    $('deadman').disabled = !canDrive();
    $('runTime').textContent = fmt(Math.min(packet.run_time, 5), 2);
    if (performance.now() > noticeUntil) $('notice').textContent = packet.safety.gate || packet.safety.reason;
    for (const side of ['left', 'right']) {
      const w = packet.wheels[side]; $(side + 'Raw').textContent = fmt(w.raw);
      $(side + 'Health').textContent = w.available ? w.health : 'UNAVAILABLE';
      $(side + 'Health').className = `badge ${!w.available ? '' : w.health === 'NORMAL' ? 'good' : w.health === 'WARNING' ? 'warning' : 'danger'}`;
      metrics(side + 'Metrics', metricKeys.map(([key, label, digits = 0]) => [label, key === 'direction' ? (w.available ? w[key] : '—') : fmt(w[key], digits)]));
      const s = packet.summary[side];
      metrics(side + 'Summary', [['total_delta','TOTAL DELTA'],['min','MIN'],['max','MAX'],['span','SPAN'],['max_step','MAX |STEP|'],['discontinuities','DISCONTINUITIES'],['post_stop_ticks','POST-STOP |TICKS|'],['avg_rpm','AVG |RPM|']].map(([key,label]) => [side.toUpperCase() + ' ' + label, fmt(s[key], key === 'avg_rpm' ? 2 : 0)]));
    }
    const post = packet.post_stop;
    $('postStatus').textContent = !post ? 'READY — tự bắt đầu sau khi DỪNG / thả DEADMAN' : `${post.status} · ${fmt(post.remaining,1)} s${post.invalid ? ' · ' + post.invalid : ''}${Object.values(post.wheels).some(w => w.false_ticks) ? ' · FALSE TICKS AFTER STOP' : ''}`;
    metrics('postMetrics', ['left','right'].flatMap(s => ['delta','ticks','false_ticks'].map(k => [`${s.toUpperCase()} ${k === 'delta' ? 'NET DELTA' : k === 'ticks' ? 'TOTAL |TICKS|' : 'FALSE TICKS'}`, post ? fmt(post.wheels[s][k]) : '—'])));
    const test = packet.stationary;
    $('stationaryStatus').textContent = test ? `${test.status} · ${fmt(test.remaining,1)} s${test.invalid ? ' · ' + test.invalid : ''}` : 'READY — tắt Bench Mode, bảo đảm bánh đứng yên';
    metrics('stationaryMetrics', ['left','right'].flatMap(s => ['start','end','span','changes','discontinuities'].map(k => [`${s.toUpperCase()} ${k.toUpperCase()}`, test ? fmt(test.wheels[s][k]) : '—'])));
    const stationaryDisabled = !connected || !packet.wheels.left.available || packet.safety.bench || test?.status === 'RUNNING';
    $('stationary30').disabled = $('stationary60').disabled = stationaryDisabled;
    const eventKey = packet.events.map(e => e.id).join(',');
    if (eventKey !== lastEvents) {
      lastEvents = eventKey;
      $('events').replaceChildren(...packet.events.slice().reverse().map(event => {
        const tr = document.createElement('tr'); tr.className = event.kind === 'DISCONTINUITY' ? 'event-danger' : 'event-warning';
        [event.timestamp.slice(11,23), `${event.side.toUpperCase()} / ${event.kind}`, event.prev, event.current, event.delta, fmt(event.rpm,2), event.pwm, event.command].forEach(value => { const td = document.createElement('td'); td.textContent = value ?? '—'; tr.append(td); }); return tr;
      }));
    }
    $('eventCount').textContent = `${packet.events.length} recent events / max 150 displayed`;
    $('recordStatus').textContent = packet.recording ? `RECORDING · ${packet.sample_count} samples` : 'NOT RECORDING';
    $('recordStatus').className = 'badge' + (packet.recording ? ' good' : '');
    $('recordStart').disabled = packet.recording || !!packet.session || packet.safety.deadman || post?.status === 'RUNNING' || test?.status === 'RUNNING';
    $('recordStop').disabled = !packet.recording;
    $('clear').disabled = packet.recording || packet.safety.deadman || post?.status === 'RUNNING' || test?.status === 'RUNNING';
    $('exportSamples').classList.toggle('disabled', !packet.session); $('exportEvents').classList.toggle('disabled', !packet.session);
    $('sessionPath').textContent = packet.session || `Session từ ${packet.summary.since} · chưa ghi CSV`;
    $('speedRatio').textContent = fmt(packet.summary.speed_ratio, 3);
    metrics('safetyMetrics', [['BENCH MODE',packet.safety.bench ? 'ACTIVE' : 'LOCKED'],['WHEELS OFF GROUND',packet.safety.confirmed ? 'CONFIRMED' : 'NO'],['DEADMAN',packet.safety.deadman ? 'HELD' : 'RELEASED'],['ESP32 WATCHDOG',packet.safety.esp32_stop === null ? 'UNKNOWN' : packet.safety.waiting_zero_ack ? 'WAITING ZERO ACK' : packet.safety.esp32_stop ? 'STOP / IDLE EXPECTED' : 'COMMAND ACTIVE'],['ROS CONNECTION',packet.ros.connected ? 'CONNECTED' : 'DISCONNECTED'],['CMD_VEL PUBLISHER',packet.ros.publisher ? 'CREATED / OPT-IN' : 'NOT CREATED'],['LINEAR.X · TOOL',fmt(packet.command.linear_x,3)],['ANGULAR.Z · TOOL',fmt(packet.command.angular_z,3)],['LINEAR.X · OBSERVED',fmt(packet.observed_command.linear_x,3)],['ANGULAR.Z · OBSERVED',fmt(packet.observed_command.angular_z,3)],['MAPPING PWM · READ ONLY',fmt(packet.mapping_pwm)],['LIMITS','0.10 m/s / 5 s']]);
    $('conflicts').textContent = packet.ros.conflicts.length || packet.ros.duplicate_node ? `CMD_VEL CONFLICT — ${packet.ros.conflicts.join(', ') || 'duplicate diagnostic node'}` : 'CMD_VEL graph: không có publisher khác';
    if (lastSession !== packet.summary.since) { lastSession = packet.summary.since; chartData = []; baseline = {left:null,right:null}; }
    const point = {at: performance.now()};
    for (const side of ['left','right']) {
      const w = packet.wheels[side]; if (w.raw !== null && baseline[side] === null) baseline[side] = w.raw;
      point[side] = {raw: w.raw === null ? null : w.raw - baseline[side], delta:w.delta, rpm:w.rpm, pwm:w.pwm};
    }
    chartData.push(point); while (chartData.length && point.at - chartData[0].at > 30000) chartData.shift();
  }
  function drawChart(id, key) {
    const canvas = $(id), rect = canvas.getBoundingClientRect(), ratio = Math.min(window.devicePixelRatio || 1, 2);
    const width = Math.round(rect.width * ratio), height = Math.round(rect.height * ratio);
    if (!width || !height) return;
    if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; }
    const ctx = canvas.getContext('2d'); ctx.setTransform(ratio,0,0,ratio,0,0); const W = rect.width, H = rect.height;
    ctx.clearRect(0,0,W,H); const now = performance.now(), valid = chartData.filter(p => now - p.at <= 30000);
    let low=0, high=1;
    for (const p of valid) for (const s of ['left','right']) { const v = p[s][key]; if (v !== null) { low=Math.min(low,v); high=Math.max(high,v); } }
    const range=high-low, pad=range*.08; low-=pad; high+=pad;
    const x=at => 54 + (at-(now-30000))/30000*(W-66), y=v => 10+(high-v)/(high-low)*(H-32);
    ctx.font='10px ui-monospace,monospace'; ctx.lineWidth=1;
    for(let i=0;i<4;i++){const v=low+(high-low)*i/3, Y=y(v);ctx.strokeStyle='#263440';ctx.beginPath();ctx.moveTo(52,Y);ctx.lineTo(W-10,Y);ctx.stroke();ctx.fillStyle='#879aaf';ctx.fillText(v.toFixed(Math.abs(v)>100?0:1),4,Y+3);}
    ctx.fillStyle='#879aaf';ctx.fillText('-30 s',54,H-5);ctx.fillText('now',W-30,H-5);
    for(const [side,color] of [['left','#59d5bf'],['right','#73a8ff']]){ctx.strokeStyle=color;ctx.lineWidth=1.4;ctx.beginPath();let segment=false;for(const p of valid){const v=p[side][key];if(v===null){segment=false;continue;}if(segment)ctx.lineTo(x(p.at),y(v));else ctx.moveTo(x(p.at),y(v));segment=true;}ctx.stroke();}
  }
  setInterval(() => { for (const [id,key] of [['chartRaw','raw'],['chartDelta','delta'],['chartRpm','rpm'],['chartPwm','pwm']]) drawChart(id,key); }, 100);
  setInterval(() => {
    const age = performance.now() - lastPacket;
    $('packetAge').textContent = lastPacket ? `Telemetry age ${Math.round(age)} ms` : 'Không có dữ liệu';
    if (connected && age > 350 && lastPacket) {
      release(); send('disarm'); localLock(); connected = false; ws.close(); $('connection').textContent = 'TELEMETRY TIMEOUT';
    } else if (connected && !document.hidden) send('heartbeat', {held});
  }, 100);
  function connect() {
    clearTimeout(reconnect); localLock(); client=null; seq=0; state=null; lastPacket=0; lease=null;
    ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
    ws.onopen = () => { connected=true; $('connection').textContent='WS CONNECTED'; };
    ws.onmessage = event => {
      const packet = JSON.parse(event.data);
      if(packet.type==='hello') client=packet.client_id;
      else if(packet.type==='telemetry') render(packet);
      else if(packet.type==='error') { release(); note(packet.message); if(packet.message.includes('CONFLICT') || packet.message.includes('OFFLINE')) localLock(); }
    };
    ws.onclose = () => { connected=false; localLock(); $('connection').textContent='WS DISCONNECTED'; $('bridgeStatus').textContent='BRIDGE UNAVAILABLE'; $('leftRaw').textContent=$('rightRaw').textContent='—'; reconnect=setTimeout(connect,1500); };
    ws.onerror = () => { release(); localLock(); };
  }
  selection(0.05); connect();
})();
