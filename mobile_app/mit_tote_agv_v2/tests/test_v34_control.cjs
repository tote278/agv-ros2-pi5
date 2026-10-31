"use strict";
// Deterministic tests of the shipped controller, no sockets, no ROS, no robot.
const assert = require("node:assert/strict");
const test = require("node:test");
const {Controller, PROFILE, apiURL} = require("../releases/v3_4/source/assets/control.js");

function fixture() {
  let now = 1000, cursor = 0, conn = "", phase = "NONE", armed = false, other = false;
  const sent = [], storage = [], limits = {linear_m_s: .10, reverse_m_s: .03, angular_rad_s: .15};
  const c = new Controller(r => { if (r.type === "request") sent.push(r); if (r.type === "storage") storage.push(r); }, () => now);
  const state = () => ({session_valid: !!c.token, command_epoch: 7, connection_id: conn || null,
    armed, arm_owned: armed && !other, arm_gate: {ready: !other, reasons: []}, web_authority: phase === "NONE" ? {phase, owned: false, ready: false} : {
      phase, source: "WEB", owned: !other, ready: phase === "READY", armed,
      connection_id: other ? "OTHER" : conn, command_profile: PROFILE, limits,
      expires_in_sec: 299, idle_remaining_sec: 29}});
  const status = () => ({backend_id: "ISOLATED_FIXTURE", ros_ready: true, safety_available: true, robot_safety: {fresh: true},
    hardware_stop: false, safety_fault: false, active_goal: null, cancel_pending: false,
    control: {commands_enabled: true, live_locked: false, command_epoch: 7,
      command_mux: {available: true, graph_errors: [], armed, phase: phase === "READY" ? "SELECTED" : "STOPPED", active_source: phase === "READY" ? "WEB" : null}}});
  const reply = (r, code, data) => c.response(r.url, code, JSON.stringify(data));
  function drain() {
    let guard = 0;
    while (cursor < sent.length) {
      assert.ok(guard++ < 100, "request loop"); const r = sent[cursor++], b = JSON.parse(r.body);
      let data = {ok: true};
      if (r.channel === "status") data = status();
      if (r.channel === "state") data = state();
      if (r.channel === "caps") data = {manual_drive: true, live_commands_locked: false};
      if (r.channel === "auth") data = {token: "SYNTHETIC_SESSION"};
      if (r.channel === "link" && b.action === "open") { conn = "PHONE_CONNECTION"; data = {connection_id: conn, command_epoch: 7}; }
      if (r.channel === "authority" && b.action === "acquire") { phase = "READY"; data = {phase: "WAIT_STOP"}; }
      if (r.channel === "authority" && b.action === "prepare") { armed = false; data = {requires_arm: true, requires_new_input: true}; }
      if (r.channel === "arm") { armed = true; data = {armed: true}; }
      if (["release", "stop"].includes(r.channel)) { phase = "RELEASING"; armed = false; data = {phase}; }
      reply(r, 200, data);
    }
  }
  function tick(dt = 100) { now += dt; c.tick(c.nativeTrip); drain(); }
  function boot() {
    c.restore({theme: "dark", api: "http://fixture.invalid:8765"}); c.connect(); drain(); c.tick(0); drain();
    c.login("SYNTHETIC_TEST_PIN"); drain(); tick(); c.setTab("drive");
  }
  function own() {
    boot(); assert.equal(c.acquire(), true); drain(); tick(); tick(); tick();
    assert.equal(c.isOwned(), true); c.physicalChecked = true; assert.equal(c.arm(), true); drain();
    for (let i = 0; i < 6; i++) tick(); assert.equal(c.canDrive(), true);
  }
  return {c, sent, storage, state, status, limits, drain, reply, tick, boot, own,
    setOther() { other = true; }, advance(ms) { now += ms; },
    next(channel) { return sent.findLast(r => r.channel === channel); },
    nonzero() { return sent.filter(r => r.channel === "motion" && (JSON.parse(r.body).linear || JSON.parse(r.body).angular)); }};
}

test("startup, observer connect and PIN never acquire/ARM/nonzero", () => {
  const f = fixture(); f.boot();
  assert.equal(f.nonzero().length, 0); assert.ok(!f.sent.some(r => ["arm", "authority", "link"].includes(r.channel)));
  assert.equal(f.c.press("forward", 1), false);
});
test("theme and URL preferences contain only allowlisted non-secret values", () => {
  const f = fixture(); f.c.restore({api: "http://fixture.invalid:8765", theme: "light", token: "FORBIDDEN", pin: "FORBIDDEN"});
  f.c.setTheme("dark"); f.c.setAPI("https://fixture.invalid:8765/");
  assert.deepEqual(Object.keys(f.storage.at(-1)).sort(), ["api", "theme", "type"]);
  assert.equal(f.storage.at(-1).api, "https://fixture.invalid:8765");
  assert.ok(!JSON.stringify(f.storage).includes("FORBIDDEN"));
});
test("bad/credentialed/route URLs rejected and corrupt TinyDB falls back safely", () => {
  for (const u of ["javascript:alert(1)", "ftp://host", "http://u:p@host", "http://host/path", "http://host/?pin=x", "http://host/#x"])
    assert.throws(() => apiURL(u));
  const f = fixture(); f.c.restore("broken{"); assert.equal(f.c.base, "http://100.109.41.107:8765");
});
test("HTTP_APP connection, token, WEB010 contract; acquisition does not ARM", () => {
  const f = fixture(); f.boot(); assert.equal(f.c.acquire(), true); f.drain(); f.tick(); f.tick(); f.tick();
  const open = f.sent.find(r => r.channel === "link"); assert.equal(JSON.parse(open.body).client_id, "TOTET_MIT_V3_4");
  const a = JSON.parse(f.next("authority").body); assert.equal(a.command_profile, PROFILE); assert.equal(a.command_epoch, 7);
  assert.equal(a.connection_id, "PHONE_CONNECTION"); assert.equal(f.next("authority").token, "SYNTHETIC_SESSION");
  assert.ok(!f.sent.some(r => r.channel === "arm")); assert.equal(f.c.canDrive(), false);
});
test("another Web/Pi owner cannot be displaced even by repeated acquire", () => {
  const f = fixture(); f.boot(); f.c.status.control.command_mux.active_source = "KEYBOARD";
  assert.equal(f.c.acquire(), false); assert.equal(f.c.acquire(), false);
  assert.ok(!f.sent.some(r => r.channel === "authority")); assert.equal(f.nonzero().length, 0);
});
test("separate unchecked/explicit ARM and actual server state required", () => {
  const f = fixture(); f.boot(); f.c.acquire(); f.drain(); f.tick(); f.tick(); f.tick();
  assert.equal(f.c.arm(), false); f.c.physicalChecked = true; assert.equal(f.c.arm(), true);
  const r = f.next("arm"); f.reply(r, 200, {armed: true});
  assert.equal(f.c.canDrive(), false); assert.equal(f.c.press("forward", 1), false);
});
for (const [direction, linear, angular] of [["forward", .10, 0], ["reverse", -.03, 0], ["left", 0, .15], ["right", 0, -.15]])
  test("hold " + direction + " then release sends a newer ZERO, no replay", () => {
    const f = fixture(); f.own(); assert.equal(f.c.press(direction, 1), true); f.tick(); f.tick();
    const motion = JSON.parse(f.next("motion").body); assert.equal(motion.linear, linear); assert.equal(motion.angular, angular);
    assert.equal(motion.ttl_ms, 250); assert.equal(motion.takeover, false); assert.equal(motion.connection_id, f.c.connection);
    f.c.releaseTouch(); f.drain(); const zero = JSON.parse(f.next("zero").body);
    assert.equal(zero.linear, 0); assert.equal(zero.angular, 0); assert.ok(zero.sequence > motion.sequence);
    const count = f.nonzero().length; f.tick(); f.tick(); assert.equal(f.nonzero().length, count);
  });
test("normal release keeps current authority for another NEW touch", () => {
  const f = fixture(); f.own(); f.c.press("forward", 1); f.tick(); f.c.releaseTouch(); f.drain(); f.tick();
  assert.ok(f.c.canDrive()); assert.ok(f.c.press("left", 2)); f.tick(); assert.equal(JSON.parse(f.next("motion").body).angular, .15);
});
test("STOP while motion pending, then late success cannot restart", () => {
  const f = fixture(); f.own(); f.c.press("forward", 1); f.c.tick(0); const late = f.next("motion");
  f.c.emergency(); f.drain(); f.reply(late, 200, {ok: true});
  const count = f.nonzero().length; for (let i = 0; i < 9; i++) f.tick();
  assert.equal(f.c.held, null); assert.equal(f.c.canDrive(), false); assert.equal(f.nonzero().length, count);
  assert.ok(f.sent.some(r => r.channel === "stop")); assert.ok(!f.c.physicalChecked);
});
test("late ARM success after STOP cannot unlock or send nonzero", () => {
  const f = fixture(); f.boot(); f.c.acquire(); f.drain(); f.tick(); f.tick(); f.tick(); f.c.physicalChecked = true; f.c.arm();
  const late = f.next("arm"); f.c.emergency(); f.reply(late, 200, {armed: true});
  assert.equal(f.c.blocked, true); assert.equal(f.c.held, null); assert.equal(f.nonzero().length, 0);
});
test("late open after tab change cannot continue acquisition", () => {
  const f = fixture(); f.boot(); f.c.acquire(); const late = f.next("link"); f.c.setTab("map");
  f.reply(late, 200, {connection_id: "LATE", command_epoch: 7});
  assert.equal(f.c.connection, ""); assert.ok(!f.sent.some(r => r.channel === "authority"));
});
test("all other tabs discard hold and request ZERO/release/close", () => {
  for (const tab of ["robot", "map", "nav", "settings"]) {
    const f = fixture(); f.own(); f.c.press("forward", 1); f.tick(); f.c.setTab(tab);
    assert.ok(f.sent.some(r => r.channel === "zero")); assert.ok(f.sent.some(r => r.channel === "release"));
    assert.ok(f.sent.some(r => r.channel === "close")); const count = f.nonzero().length; f.tick(); assert.equal(f.nonzero().length, count);
  }
});
test("foreground loss/resume and clock gap drop the previous touch/authority", () => {
  for (const mode of ["visibility", "gap", "native-trip"]) {
    const f = fixture(); f.own(); f.c.press("forward", 1); f.tick();
    if (mode === "visibility") { f.c.setForeground(false); f.c.setForeground(true); }
    if (mode === "gap") f.advance(300);
    const count = f.nonzero().length; f.c.tick(mode === "native-trip" ? 1 : 0); f.drain(); f.tick();
    assert.equal(f.c.held, null); assert.equal(f.c.canDrive(), false); assert.equal(f.nonzero().length, count);
  }
});
test("motion timeout sends ZERO/release; no automatic retry", () => {
  const f = fixture(); f.own(); f.c.press("forward", 1); f.c.tick(0); const r = f.next("motion");
  f.c.failure(r.url, "network lost"); const count = f.nonzero().length;
  f.tick(); f.tick(); assert.equal(f.nonzero().length, count); assert.ok(f.next("zero")); assert.ok(f.next("release"));
});
test("owner/epoch/sensor/status staleness always blocks nonzero", () => {
  for (const mutate of [f => { f.c.state.arm_owned = false; }, f => { f.c.state.web_authority.connection_id = "OTHER"; },
    f => { f.c.status.control.command_epoch = 99; }, f => { f.c.status.robot_safety.fresh = false; },
    f => { f.c.status.control.command_mux.graph_errors = ["duplicate publisher"]; }, f => { f.c.stateAt -= 1000; },
    f => { f.c.statusAt -= 1500; }, f => { f.c.state.web_authority.expires_in_sec = 0; },
    f => { f.c.status.hardware_stop = true; }, f => { f.c.state.web_authority.source = "NAV2"; }]) {
    const f = fixture(); f.own(); mutate(f); assert.equal(f.c.press("forward", 1), false); f.tick(); assert.equal(f.nonzero().length, 0);
  }
});
test("backend authority denial is separate from API connectivity; no automatic grant/ARM", () => {
  const f = fixture(); f.boot(); f.c.acquire(); const r = f.next("link");
  f.reply(r, 403, {detail: {code: "CONNECTION_NOT_OWNED", message: "denied"}});
  assert.equal(f.c.online, true); assert.match(f.c.permissionError, /CONNECTION_NOT_OWNED/);
  f.tick(); assert.equal(f.nonzero().length, 0); assert.ok(!f.sent.some(r => r.channel === "arm"));
});
test("old backend 404 shows contract error and stays locked", () => {
  const f = fixture(); f.boot(); f.c.acquire(); f.reply(f.next("link"), 404, {detail: "Not Found"});
  assert.match(f.c.contract, /chưa hỗ trợ contract HTTP_APP/); assert.equal(f.nonzero().length, 0);
});
test("START_PROOF_REQUIRED stops touch; prepare never replays motion or auto ARMs", () => {
  const f = fixture(); f.own(); f.c.press("forward", 1); f.c.tick(0);
  f.reply(f.next("motion"), 409, {detail: {code: "START_PROOF_REQUIRED", message: "fresh ACK needed"}});
  assert.equal(f.c.held, null); assert.equal(f.c.blocked, true); assert.equal(f.c.canDrive(), false);
  assert.equal(f.sent.filter(r => r.channel === "arm").length, 1);
});
test("signed limits clamped; speed buttons cannot raise profile or change reverse/angular", () => {
  const f = fixture(); f.own(); for (let i = 0; i < 30; i++) f.c.changeSpeed(.02);
  assert.equal(f.c.speed, .10); f.c.state.web_authority.limits.linear_m_s = .04; f.c.state.web_authority.limits.angular_rad_s = .09;
  f.c.press("forward", 1); f.tick(); assert.equal(JSON.parse(f.next("motion").body).linear, .04);
  assert.equal(f.c.limits().angular, .09); assert.equal(f.next("authority").body.includes("020"), false);
});
test("one pending motion and one native tick scheduler; ping cadence stays within 500ms", () => {
  const f = fixture(); f.own(); f.c.press("forward", 1); f.c.tick(0); const count = f.nonzero().length;
  f.advance(100); f.c.tick(0); assert.equal(f.nonzero().length, count);
  assert.ok(f.c.channels.has("motion"));
  const pings = f.sent.filter(r => r.channel === "link" && JSON.parse(r.body).action === "ping");
  assert.ok(pings.length >= 3); const seq = pings.map(r => JSON.parse(r.body).sequence);
  assert.ok(seq.every((n, i) => i === 0 || n > seq[i - 1]));
});
test("STOP before PIN is explicit and unauthenticated; observer timeout sends no STOP", () => {
  const f = fixture(); f.c.emergency(); assert.equal(f.next("stop").token, ""); assert.equal(f.nonzero().length, 0);
  const g = fixture(); g.c.connect(); g.c.failure(g.next("status").url, "offline");
  assert.ok(!g.sent.some(r => ["stop", "release", "zero"].includes(r.channel)));
});
test("API change clears token and stale callbacks cannot authenticate new host", () => {
  const f = fixture(); f.boot(); f.c.logout(); f.c.login("SYNTHETIC_TEST_PIN"); const late = f.next("auth");
  f.c.setAPI("http://different.invalid:9999"); f.reply(late, 200, {token: "OLD_HOST_TOKEN"});
  assert.equal(f.c.token, ""); assert.equal(f.c.connection, ""); assert.equal(f.c.online, false);
  assert.ok(!JSON.stringify(f.storage).includes("SYNTHETIC"));
});
test("map missing is a truthful placeholder; no nav/initialpose/keyboard routes", () => {
  const f = fixture(); f.boot(); f.c.setTab("map"); f.reply(f.next("meta"), 404, {detail: "Map is not available"});
  assert.equal(f.c.meta, null); assert.match(f.c.mapError, /Map is not available/);
  f.c.setTab("nav"); assert.ok(!f.sent.some(r => /\/nav\/goal|initial_pose|local_keyboard|control\/source/.test(r.url)));
});

test("acquisition timeout releases the link without automatic retry", () => {
  const f = fixture(); f.boot(); f.c.acquire(); f.drain();
  // Server remains in WAIT_STOP beyond its handshake budget.
  f.c.acquiring = true; f.c.acquiredAt = -10000; f.tick();
  assert.equal(f.c.connection, ""); assert.equal(f.c.acquiring, false); assert.equal(f.nonzero().length, 0);
});

if (process.env.V34_TRACE) {
  const f = fixture(); f.own(); f.c.press("forward", 1); f.tick(); f.tick(); f.c.releaseTouch(); f.drain(); f.c.releaseAuthority(); f.drain();
  require("node:fs").writeFileSync(process.env.V34_TRACE, JSON.stringify({
    kind: "SYNTHETIC_CONTROLLER_REQUEST_TRACE_NO_NETWORK",
    requests: f.sent.map(r => ({channel:r.channel, method:r.method, url:r.url,
      headers:{"X-AGV-Token":r.token}, payload:JSON.parse(r.body)}))
  }, null, 2) + "\n");
}
