"use strict";
const assert = require("node:assert/strict"), test = require("node:test");
const {fixture} = require("./test_v343_control.cjs");
test("held input rejects STOP ACK preparation even between motion requests",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.tick();
 assert.equal(f.c.channels.has("motion"),false); // actual gap that enabled flashing button
 const before=f.sent.length;
 assert.equal(f.c.prepare(),false);
 assert.equal(f.c.held,"forward");assert.equal(f.sent.length,before);
});
test("pre-ARM telemetry cannot overwrite confirmed ARM and STOP ACK",()=>{
 const f=fixture();f.boot();f.c.acquire();f.drain();f.tick();f.tick();f.tick();
 f.c.request("status");const old=f.next("status"),snap=f.status();snap.stop_status={confirmed:false,state:"OLD_SAMPLE"};
 f.c.physicalChecked=true;assert.ok(f.c.arm());
 f.reply(f.next("arm"),200,{armed:true});
 // Server's current state is armed; old HTTP status was sampled before ARM.
 const fresh=f.state();fresh.armed=fresh.arm_owned=fresh.web_authority.armed=true;
 f.reply(f.next("state"),200,fresh);
 f.reply(old,200,snap);
 assert.notEqual(f.c.status?.stop_status?.state,"OLD_SAMPLE");
});
test("state sampled before prepare completion cannot replace new STOP proof",()=>{
 const f=fixture();f.own();f.setContinuation();f.c.prepare();
 f.c.request("state");const old=f.next("state"),snap=f.state();
 snap.arm_gate={ready:false,reasons:["OLD_ACK"],checks:[{code:"UART_STOP_PROOF",state:"FAIL"}]};
 f.reply(f.next("authority"),200,{requires_arm:false});f.reply(old,200,snap);
 assert.notDeepEqual(f.c.state?.arm_gate?.reasons,["OLD_ACK"]);
});
test("status from earlier command epoch cannot downgrade a new session",()=>{
 const f=fixture();f.own();f.c.request("status");const old=f.next("status"),snap=f.status();snap.stop_status={confirmed:false,state:"OLD_SAMPLE"};
 f.c.request("state");const current=f.state();current.command_epoch=8;f.reply(f.next("state"),200,current);
 f.reply(old,200,snap);
 assert.notEqual(f.c.status?.stop_status?.state,"OLD_SAMPLE");
});
test("fresh same-epoch revoke remains authoritative after fencing old callbacks",()=>{
 const f=fixture();f.own();f.c.press("forward",1);f.tick();
 f.c.request("state");const revoked=f.state();revoked.armed=revoked.arm_owned=false;
 revoked.web_authority={phase:"NONE",owned:false,reason:"WEB_SOURCE_LEASE_LOST"};
 f.reply(f.next("state"),200,revoked);
 assert.equal(f.c.connection,"");assert.equal(f.c.held,null);assert.equal(f.c.canDrive(),false);
});
