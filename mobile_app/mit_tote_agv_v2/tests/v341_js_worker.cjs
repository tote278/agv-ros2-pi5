"use strict";
// Runs the shipped controller. Only the Android bridge/clock are external here.
const vm=require('node:vm'),rl=require('node:readline');
const {Controller}=require(process.argv[2]);
let now=1000,messages=[];const WALL=1700000000000;
Date.now=()=>WALL+now;
const c=new Controller(m=>messages.push(m),()=>now);
globalThis.c=c;globalThis.window=globalThis;console.info=()=>{}; // diagnostics are returned in the RPC result
// Same entry points as app.js; actual DOM/lifecycle also tested in Chromium.
globalThis.TotetNative={
 tick:(trip,at)=>c.tick(trip,at),response:(...a)=>c.response(...a),failure:(...a)=>c.failure(...a),
 restore:raw=>c.restore(raw),heartbeat:(...a)=>c.heartbeat(...a),
 pause:(trip)=>{c.nativeTrip=trip;c.pauseInput('NATIVE_INPUT_PAUSE');},
 interrupt:()=>c.interrupt(),emergency:()=>c.emergency(true),back:()=>c.setTab('robot'),
 nativeError:()=>c.interrupt('NATIVE_ERROR'),nativeStopReply:()=>{}
};
rl.createInterface({input:process.stdin}).on('line',line=>{
 try{const q=JSON.parse(line);now=q.now;let result=vm.runInThisContext(q.js||'null');
 const state={connection:c.connection,token:!!c.token,armed:c.state?.armed,owned:c.isOwned(),canDrive:c.canDrive(),
 held:c.held,online:c.online,blocked:c.blocked,message:c.message,permission:c.permissionError,
 motionSeq:c.motionSeq,channels:[...c.channels.keys()],diagnostics:c.diagnostics.slice(-12)};
 process.stdout.write(JSON.stringify({messages,state,result:result===undefined?null:result})+'\n');messages=[];
 }catch(e){process.stdout.write(JSON.stringify({error:e.stack})+'\n');}
});
