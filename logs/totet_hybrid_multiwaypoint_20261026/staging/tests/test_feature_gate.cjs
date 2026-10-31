const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(__dirname+'/../mobile_app/web_control/app.js','utf8');
const block=source.match(/\/\/ BEGIN MISSION CAPABILITY GATE([\s\S]*?)\/\/ END MISSION CAPABILITY GATE/);
assert.ok(block,'frontend lacks server-confirmed capability gate; current mount is unconditional');
const create=vm.runInNewContext(block[1]+';createMissionCapabilityGate');
(async()=>{
let checks=0;function ok(v,msg){assert.ok(v,msg);checks++;}
function fixture(supported=true){
 const f={ctx:{token:null,authenticated:false,available:true,backend:'boot',socket:{}},calls:[],mounts:0,loads:0,shows:0,hides:0,destroys:0,fail:null};
 f.gate=create({context:()=>({...f.ctx}),api:async path=>{f.calls.push(path);if(f.fail)throw Error(f.fail);return path==='/api/v1/health'?{backend_id:'boot',features:{multi_waypoint:{supported,api_version:1}}}:{mission:{state:'IDLE'},grants_motion:false};},load:async()=>{f.loads++;return {};},mount:(_mod,_initial,unavailable)=>{f.mounts++;f.unavailable=unavailable;return {destroy(){f.destroys++;}};},show:()=>f.shows++,hide:()=>{f.hides++;f.reenter?.();}});
 f.login=()=>{f.ctx.token='FIXTURE';f.ctx.authenticated=true;};return f;
}
let f=fixture(false);await f.gate.refresh();ok(f.calls.length===0,'before login no feature/mission probe');
f.login();for(let i=0;i<10;i++)await f.gate.refresh();ok(f.mounts===0&&f.loads===0,'OFF no mount or module loading');ok(f.calls.length===1&&f.calls[0]==='/api/v1/health','OFF no repeated mission404 requests');
f=fixture(true);f.login();await f.gate.refresh();ok(f.mounts===1&&f.shows===1&&f.loads===1,'ON authenticated supported mounts');ok(f.calls.includes('/api/v1/nav/mission'),'ON verifies authenticated API before mount');
f.ctx.token=null;f.ctx.authenticated=false;await f.gate.refresh();ok(f.destroys===1,'logout removes UI and polling');
f=fixture(true);f.login();f.fail='401';await f.gate.refresh();ok(f.mounts===0&&f.shows===0,'auth error fail closed');
f=fixture(true);f.login();f.fail='503';await f.gate.refresh();ok(f.mounts===0,'API loss fail closed');
f=fixture(true);f.login();await f.gate.refresh();f.unavailable();ok(f.destroys===1,'mission API error tears down UI');await f.gate.refresh();ok(f.mounts===1,'no immediate remount/poll loop after failure');
f=fixture(true);f.login();let finish;f.gate=create({context:()=>({...f.ctx}),api:()=>new Promise(r=>finish=r),load:async()=>({}),mount:()=>{f.mounts++;},show:()=>{},hide:()=>{}});let pending=f.gate.refresh();f.ctx.socket={};f.ctx.token=null;await f.gate.refresh();finish({backend_id:'boot',features:{multi_waypoint:{supported:true,api_version:1}}});await pending;ok(f.mounts===0,'stale capability after logout/reconnect cannot mount');
f=fixture(true);f.login();const api=async path=>path==='/api/v1/health'?{backend_id:'old',features:{multi_waypoint:{supported:true,api_version:1}}}:{mission:{state:'IDLE'},grants_motion:false};f.gate=create({context:()=>({...f.ctx}),api,load:async()=>({}),mount:()=>{f.mounts++;},show:()=>{},hide:()=>{}});await f.gate.refresh();ok(f.mounts===0,'backend boot mismatch fail closed');
f=fixture(true);f.login();await f.gate.refresh();f.ctx.socket={};f.reenter=()=>f.gate.refresh();await f.gate.refresh();ok(f.mounts===2,'hide/updateStatus reentry must not mount twice');
f=fixture(true);f.login();await f.gate.refresh();const oldFailure=f.unavailable;f.ctx.socket={};await f.gate.refresh();const destroyed=f.destroys;oldFailure();ok(f.destroys===destroyed,'old API error must not remove a newer feature session');
f=fixture(true);f.login();f.ctx.authenticated=false;await f.gate.refresh();ok(f.calls.length===0&&f.mounts===0,'token without server authentication cannot enable feature');
f=fixture(true);f.login();f.gate=create({context:()=>({...f.ctx}),api:async()=>({backend_id:'boot'}),load:async()=>{f.loads++;return {};},mount:()=>{f.mounts++;},show:()=>{},hide:()=>{}});await f.gate.refresh();ok(f.mounts===0&&f.loads===0,'older backend without capability remains baseline UI');
f=fixture(true);f.login();f.gate=create({context:()=>({...f.ctx}),api:async path=>{f.calls.push(path);if(path==='/api/v1/nav/mission')throw Error('404');return {backend_id:'boot',features:{multi_waypoint:{supported:true,api_version:1}}};},load:async()=>{f.loads++;return {};},mount:()=>{f.mounts++;},show:()=>{},hide:()=>{}});await f.gate.refresh();await f.gate.refresh();ok(f.mounts===0&&f.loads===0&&f.calls.length===2,'ON but missing API fails closed without retry loop');
console.log(checks+' capability gate assertions PASS; no network/ROS.');
})().catch(e=>{console.error(e);process.exitCode=1;});
