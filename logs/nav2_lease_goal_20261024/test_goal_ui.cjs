const fs=require('fs'),vm=require('vm'),assert=require('assert');
const code=fs.readFileSync(process.argv[2]||'mobile_app/web_control/app.js','utf8');
function fn(name){let start=code.indexOf('function '+name+'(');assert(start>=0);let i=code.indexOf('{',start)+1,d=1;for(;d;i++){if(code[i]==='{')d++;if(code[i]==='}')d--;}return code.slice(start,i);}
const els={},calls=[],state={status:{control:{command_mux:{active_source:'NAV2'}}},preview:{kind:'goal',points:[{x:1,y:2,yaw_deg:0}],preview_id:'TEST'},executing:false};let finish;
const box={state,$:id=>els[id]??={},displayStatus:()=>state.status,message:()=>{},canRefreshWebStop:()=>false,updateConfirmation:()=>{},validatePreview:()=>{},api:(p)=>{calls.push(p);return new Promise(r=>finish=r)},event:()=>{},demo:false,invalidate:()=>{state.preview=null;},};vm.createContext(box);vm.runInContext('async '+fn('execute')+'\n'+fn('hasSourceAuthority')+'\n'+fn('switchMode'),box);
(async()=>{
box.switchMode('initial');assert.equal(els.mapMode.value,'goal');assert(state.preview);
const one=box.execute();await box.execute();assert.deepEqual(calls,['/api/v1/nav/goal']);finish({message:'MOCK'});await one;assert(!state.preview);assert(!state.executing);
state.preview={kind:'goal',points:[{}]};box.canRefreshWebStop=()=>true;await assert.rejects(()=>box.execute());assert.equal(calls.length,1);
box.canRefreshWebStop=()=>false;box.validatePreview=()=>{throw Error('authority lost')};await assert.rejects(()=>box.execute());assert.equal(calls.length,1);
console.log('PASS 4 UI scenarios: initialpose blocked; one final POST/no slow readiness; stale ACK/no replay; lost authority/no dispatch');
})().catch(e=>{console.error(e);process.exitCode=1;});
