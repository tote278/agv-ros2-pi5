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
 dispatch:(...a)=>{if(c.dispatch)c.dispatch(...a);},
 restore:raw=>c.restore(raw),heartbeat:(...a)=>c.heartbeat(...a),
 heartbeatExpired:(...a)=>c.heartbeatExpired(...a),
 pause:(trip)=>{c.nativeTrip=trip;c.pauseInput('NATIVE_INPUT_PAUSE');},
 interrupt:(trigger,trip)=>{c.nativeTrip=trip;c.interrupt(trigger,trigger==='BACK_PRESSED'?{caller:'native.Trip',trigger,kind:'exit'}:trigger==='NATIVE_RUNTIME_ERROR'?{caller:'native.Trip',trigger,kind:'fault'}:undefined);},emergency:()=>c.emergency(true),back:()=>c.setTab('robot'),
 releaseTrace:data=>c.trace('RELEASE_NATIVE_DISPATCH',{caller:data.caller,trigger:data.trigger,kind:data.kind,connection_at_dispatch:data.connection_id}),nativeError:()=>c.interrupt('NATIVE_ERROR',{caller:'native.error',trigger:'NATIVE_RUNTIME_ERROR',kind:'fault'}),nativeStopReply:()=>{}
};
rl.createInterface({input:process.stdin}).on('line',line=>{
 try{const q=JSON.parse(line);now=q.now;let result=vm.runInThisContext(q.js||'null');
 const state={connection:c.connection,token:!!c.token,armed:c.state?.armed,owned:c.isOwned(),canDrive:c.canDrive(),
 held:c.held,online:c.online,blocked:c.blocked,message:c.message,permission:c.permissionError,
 motionSeq:c.motionSeq,channels:[...c.channels.keys()],diagnostics:c.diagnostics.slice(-12)};
 process.stdout.write(JSON.stringify({messages,state,result:result===undefined?null:result})+'\n');messages=[];
 }catch(e){process.stdout.write(JSON.stringify({error:e.stack})+'\n');}
});
