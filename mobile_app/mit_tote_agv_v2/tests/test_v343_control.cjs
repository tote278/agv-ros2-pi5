"use strict";
// P0 regressions: real shipped JS; deterministic Web transport, no sockets/ROS.
const assert = require("node:assert/strict");
const test = require("node:test");
const {Controller, PROFILE} = require(process.env.V343_CONTROL || "../releases/v3_4_3/source/assets/control.js");
function fixture() {
  let now = 1000, cursor = 0, conn = "", phase = "NONE", armed = false, other = false, continuation = false;
  const sent = [], storage = [], limits = {linear_m_s: .10, reverse_m_s: .03, angular_rad_s: .15};
  const c = new Controller(r => { if (r.type === "request") sent.push(r); if (r.type === "storage") storage.push(r); }, () => now);
  const state = () => ({session_valid: !!c.token, command_epoch: 7, connection_id: conn || null,
    armed, arm_owned: armed && !other, arm_gate: {ready: !other, reasons: []}, web_authority: phase === "NONE" ? {phase, owned: false, ready: false} : {
      phase, source: "WEB", owned: !other, ready: phase === "READY", armed,
      connection_id: other ? "OTHER" : conn, command_profile: PROFILE, limits,
      expires_in_sec: 299, idle_remaining_sec: 29, heartbeat_authenticated: true, heartbeat_age_sec: 0}});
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
      if (r.channel === "authority" && b.action === "prepare") { if(!continuation) armed = false; data = {requires_arm: !continuation, requires_new_input: true}; }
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
    setOther() { other = true; }, setContinuation() {continuation=true;}, advance(ms) { now += ms; },
    next(channel) { return sent.findLast(r => r.channel === channel); },
    nonzero() { return sent.filter(r => r.channel === "motion" && (JSON.parse(r.body).linear || JSON.parse(r.body).angular)); }};
}

// These fail on V3.4 because local frame jitter releases a healthy server owner.
test("C: a 300ms JS frame gap stops input but preserves the confirmed owner and ARM", () => {
 const f=fixture(); f.own(); f.c.press("forward",1); f.tick(); const conn=f.c.connection;
 f.tick(300);
 assert.equal(f.c.held,null); assert.equal(f.c.connection,conn);
 assert.ok(f.c.state.armed); assert.ok(!f.sent.some(r=>r.channel==="release"||r.channel==="close"));
 f.tick(); assert.ok(f.c.press("left",2)); f.tick();
 assert.equal(f.sent.filter(r=>r.channel==="arm").length,1);
});
test("C: native input fence is not evidence of lease revocation", () => {
 const f=fixture(); f.own(); f.c.press("forward",1); f.tick(); const conn=f.c.connection;
 f.c.tick(1); f.drain();
 assert.equal(f.c.held,null); assert.equal(f.c.connection,conn); assert.equal(f.c.online,true);
 assert.ok(!f.sent.some(r=>r.channel==="release"||r.channel==="close"));
});
test("B: late rejected motion overtaken by TouchUp ZERO cannot revoke the session", () => {
 const f=fixture(); f.own(); const conn=f.c.connection;
 f.c.press("forward",1); f.c.tick(0); const old=f.next("motion");
 f.c.releaseTouch(); const zero=f.next("zero"); f.reply(zero,200,{ok:true});
 f.reply(old,409,{detail:{code:"STALE_MOTION_SEQUENCE"}});
 assert.equal(f.c.connection,conn); assert.equal(f.c.online,true); assert.equal(f.c.blocked,false);
 assert.ok(!f.sent.some(r=>r.channel==="release"||r.channel==="close"));
});
test("C: delayed motion response pauses input without pretending HTTP is disconnected", () => {
 const f=fixture(); f.own(); f.c.press("forward",1); f.c.tick(0); const motion=f.next("motion"), conn=f.c.connection;
 f.advance(290); f.c.response(motion.url,200,{ok:true}); f.drain();
 assert.equal(f.c.held,null); assert.equal(f.c.connection,conn); assert.equal(f.c.online,true);
 assert.ok(!f.sent.some(r=>r.channel==="release"||r.channel==="close"));
});
test("A/B: one acquire + one ARM, 2s forward then left, 30 short touches, forward again", () => {
 const f=fixture(); f.own(); const conn=f.c.connection;
 f.c.press("forward",1); for(let i=0;i<20;i++)f.tick(); f.c.releaseTouch(); f.drain(); f.tick();
 for(let i=0;i<30;i++){
  assert.ok(f.c.press(i%2?"forward":"left",i+2)); f.tick(); f.c.releaseTouch(); f.drain(); f.tick();
 }
 assert.ok(f.c.press("forward",40));f.tick();f.c.releaseTouch();f.drain();
 assert.equal(f.c.connection,conn);assert.equal(f.sent.filter(r=>r.channel==="arm").length,1);
 assert.equal(f.sent.filter(r=>r.channel==="authority"&&JSON.parse(r.body).action==="acquire").length,1);
 assert.equal(f.sent.filter(r=>r.channel==="release"||r.channel==="close").length,0);
});

test("C: JS budget does not free the still-busy native motion channel or overlap HTTP",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.c.tick(0);const old=f.next("motion"),n=f.nonzero().length;
 f.advance(290);f.c.tick(0);
 assert.equal(f.c.held,null);assert.equal(f.c.channels.get("motion"),old.url);
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.online,true);
 f.c.press("left",2);f.c.tick(0);assert.equal(f.nonzero().length,n);
});
test("telemetry stale is distinct from HTTP online and does not silently release owner",()=>{
 const f=fixture();f.own();const conn=f.c.connection;f.c.statusAt-=1500;
 f.c.press("forward",1);f.c.tick(0);f.drain();
 assert.equal(f.c.connection,conn);assert.equal(f.c.online,true);
 assert.ok(!f.sent.some(r=>r.channel==="release"));
});
test("START_PROOF_REQUIRED retains owner and prepare continuation never auto ARMs/replays",()=>{
 const f=fixture();f.own();const conn=f.c.connection;f.c.press("forward",1);f.c.tick(0);
 f.reply(f.next("motion"),409,{detail:{code:"START_PROOF_REQUIRED"}});f.drain();
 assert.equal(f.c.connection,conn);assert.equal(f.c.canDrive(),false);assert.equal(f.c.held,null);
 f.setContinuation();assert.ok(f.c.prepare());f.drain();
 for(let i=0;i<3;i++)f.tick();assert.ok(f.c.canDrive());assert.equal(f.c.held,null);
 assert.equal(f.sent.filter(r=>r.channel==="arm").length,1);
});
test("state response before acquire cannot cancel a newer action or roll back command epoch",()=>{
 const f=fixture();f.own();f.c.request("state");const old=f.next("state");
 f.c.actionEpoch++;f.reply(old,200,{session_valid:true,command_epoch:1,web_authority:{phase:"NONE",owned:false}});
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.commandEpoch,7);
});
test("background/tab/offline and explicit STOP still require deliberate new authorization",()=>{
 for(const action of [c=>c.setForeground(false),c=>c.setTab("robot"),c=>c.interrupt("OFFLINE",{caller:"window.offline",trigger:"NETWORK_OFFLINE",kind:"fault"}),c=>c.emergency()]){
  const f=fixture();f.own();f.c.press("forward",1);f.tick();action(f.c);f.drain();
  assert.equal(f.c.connection,"");assert.equal(f.c.held,null);assert.equal(f.c.canDrive(),false);
  assert.ok(f.sent.some(r=>r.channel==="release"));
 }
});
test("reconnect accepts a new backend epoch while rejecting rollback within that connection",()=>{
 const sent=[];const c=new Controller(r=>{if(r.type==="request")sent.push(r);},()=>1000);
 c.commandEpoch=19;c.connect();
 const first=sent.findLast(r=>r.channel==="state");
 c.response(first.url,200,{session_valid:false,command_epoch:1,web_authority:{phase:"NONE",owned:false}});
 assert.equal(c.commandEpoch,1);assert.equal(c.stateAt,1000);
 c.request("state");const second=sent.findLast(r=>r.channel==="state");
 c.response(second.url,200,{session_valid:false,command_epoch:0,web_authority:{phase:"NONE",owned:false}});
 assert.equal(c.commandEpoch,1);
});
test("backend identity change clears epoch baseline and rejects the earlier state callback",()=>{
 const f=fixture();f.own();f.c.request("state");const oldState=f.next("state");
 f.c.request("status");const q=f.next("status");
 f.reply(q,200,{...f.status(),backend_id:"RESTARTED_BACKEND"});
 assert.equal(f.c.connection,"");assert.equal(f.c.commandEpoch,null);assert.equal(f.c.state,null);
 f.reply(oldState,200,f.state());assert.equal(f.c.state,null);
 f.c.request("state");f.reply(f.next("state"),200,{session_valid:false,command_epoch:0,web_authority:{phase:"NONE",owned:false}});
 assert.equal(f.c.commandEpoch,0);assert.ok(f.c.state);
 assert.equal(f.c.held,null);assert.equal(f.c.canDrive(),false);
});
test("ZERO transport failure is not evidence that a healthy owner was revoked",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.tick();f.c.releaseTouch();
 f.reply(f.next("zero"),0,{detail:"Native HTTP timeout"});
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.state.armed,true);
 assert.equal(f.c.online,true);assert.equal(f.c.held,null);
 assert.equal(f.sent.filter(r=>r.channel==="release"||r.channel==="close").length,0);
});
test("STALE_MOTION_SEQUENCE response to ZERO pauses input without releasing current owner",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.tick();f.c.releaseTouch();
 f.reply(f.next("zero"),409,{detail:{code:"STALE_MOTION_SEQUENCE"}});
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.held,null);
 assert.equal(f.sent.filter(r=>r.channel==="release"||r.channel==="close").length,0);
});
test("current motion sequence rejection requires new input and state, never owner release",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.c.tick(0);
 f.reply(f.next("motion"),409,{detail:{code:"STALE_MOTION_SEQUENCE"}});f.drain();
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.held,null);assert.equal(f.c.state.armed,true);
 assert.equal(f.sent.filter(r=>r.channel==="release"||r.channel==="close").length,0);
});
test("delayed JS heartbeat confirmation stops input but cannot revoke a server-confirmed owner",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.tick();
 f.c.leaseUntil=f.c.now()-1;f.c.tick(0);
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.held,null);assert.equal(f.c.canDrive(),false);
 assert.equal(f.sent.filter(r=>r.channel==="release"||r.channel==="close").length,0);
 f.c.heartbeat(f.c.connection,200,{connection_id:f.c.connection},Date.now());f.drain();f.tick();
 assert.equal(f.c.held,null);assert.equal(f.c.state.armed,true);
});
test("old ZERO error from an earlier command epoch cannot revoke a newer valid epoch",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.tick();f.c.releaseTouch();const q=f.next("zero");
 f.c.commandEpoch=8;f.reply(q,409,{detail:{code:"STALE_COMMAND_EPOCH"}});
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.held,null);
 assert.equal(f.sent.filter(r=>r.channel==="release"||r.channel==="close").length,0);
});
test("unclassified interrupt and generic HTTP conflict only pause a still-valid owner",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.c.tick(0);
 f.reply(f.next("motion"),409,{detail:"Temporary request conflict"});f.drain();
 f.c.interrupt("Unclassified UI event");f.drain();
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.held,null);
 assert.equal(f.sent.filter(r=>r.channel==="release"||r.channel==="close").length,0);
});
test("operator RELEASE carries caller, trigger and correlation fields without secrets",()=>{
 const f=fixture();f.own();f.c.releaseAuthority("Operator returns owner",{caller:"ui.release",trigger:"OPERATOR_RELEASE",kind:"operator"});
 const q=f.next("release");assert.equal(q.releaseCaller,"ui.release");assert.equal(q.releaseTrigger,"OPERATOR_RELEASE");
 assert.equal(q.connectionId,"PHONE_CONNECTION");assert.equal(q.phase,"READY");
 const log=f.c.releaseDiagnostics.find(e=>e.event==="RELEASE_DISPATCH");
 assert.equal(log.caller,"ui.release");assert.equal(log.connection_id,"PHONE_CONNECTION");
 assert.equal(log.phase,"READY");assert.ok(Number.isFinite(log.wall_ms));
 assert.equal(log.native_trip,0);assert.ok(Number.isInteger(log.generation));
 assert.ok(!JSON.stringify(f.c.releaseDiagnostics).includes("SYNTHETIC_SESSION"));
});
test("raw unclassified request cannot bypass release or close intent guards",()=>{
 const f=fixture();f.own();
 f.c.releaseAuthority("Unclassified callback");
 assert.equal(f.c.request("release",{action:"release",connection_id:f.c.connection}),false);
 assert.equal(f.c.request("close",{action:"close",connection_id:f.c.connection}),false);
 assert.equal(f.c.connection,"PHONE_CONNECTION");
});
test("ARM cannot be sent again while the server still confirms this owner armed",()=>{
 const f=fixture();f.own();const n=f.sent.filter(r=>r.channel==="arm").length;
 assert.equal(f.c.arm(),false);
 assert.equal(f.sent.filter(r=>r.channel==="arm").length,n);
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.canDrive(),true);
});
test("ARM waits for fresh STOP proof and exposes prepare instead of using stale proof",()=>{
 const f=fixture();f.boot();assert.ok(f.c.acquire());f.drain();for(let i=0;i<3;i++)f.tick();f.c.physicalChecked=true;
 f.c.state.arm_gate={ready:false,checks:[{code:"UART_STOP_PROOF",state:"FAIL"}],reasons:["STOP ACK chưa mới"]};
 assert.equal(f.c.arm(),false);
 assert.equal(f.sent.filter(r=>r.channel==="arm").length,0);
 assert.ok(f.c.startProofRequired);assert.ok(f.c.prepare());f.drain();
 assert.equal(f.sent.filter(r=>r.channel==="arm").length,0);
});
test("409 ARM refusal is attributed to its endpoint and a newer confirmed ARM can recover without replay",()=>{
 const f=fixture();f.own();
 // Old cached snapshot missed ARM, but the real server retained it.
 f.c.state.armed=false;f.c.state.web_authority.armed=false;f.c.status.control.command_mux.armed=false;
 assert.ok(f.c.arm());const arm=f.next("arm");
 f.reply(arm,409,{detail:"Transport/approval chưa xác nhận an toàn; không ARM, không gửi chuyển động"});
 assert.equal(f.c.connection,"PHONE_CONNECTION");assert.equal(f.c.held,null);
 assert.ok(f.c.permissionError.includes("ARM"));
 f.drain();for(let i=0;i<3;i++)f.tick();
 assert.equal(f.c.canDrive(),true);assert.equal(f.c.held,null);
 assert.equal(f.sent.filter(r=>r.channel==="release"||r.channel==="close").length,0);
 const event=f.c.diagnostics.find(e=>e.event==="HTTP_FAILURE"&&e.channel==="arm");
 assert.equal(event.endpoint,"/api/v1/control/arm");assert.equal(event.code,409);
 assert.equal(event.connection_id,"PHONE_CONNECTION");
});
test("an ARM response cannot be followed by another ARM using a state requested before that response",()=>{
 const f=fixture();f.boot();assert.ok(f.c.acquire());f.drain();for(let i=0;i<3;i++)f.tick();f.c.physicalChecked=true;
 f.c.request("state");const old=f.next("state");assert.ok(f.c.arm());
 f.reply(f.next("arm"),200,{armed:true});
 f.reply(old,200,f.state());
 assert.equal(f.c.arm(),false);
});

// Shared transport fixture for later lifecycle regressions; no production IO.
module.exports = {fixture};
