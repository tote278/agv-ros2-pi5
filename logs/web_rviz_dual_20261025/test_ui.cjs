const fs=require('fs'),vm=require('vm'),assert=require('assert');const p=process.argv[2];const code=fs.readFileSync(p,'utf8');
function fn(name){let at=code.indexOf('function '+name+'(');assert(at>=0,name);let i=code.indexOf('{',at)+1,d=1;for(;d;i++){if(code[i]==='{')d++;if(code[i]==='}')d--;}return code.slice(at,i);}
let calls=[],elements={},state={armAcknowledged:true,desiredNavigationClient:'RVIZ',status:{control:{web_authority:{owned:true,ready:true,source:'NAV2',navigation_client:'RVIZ'}}}};
const b={state,$:id=>elements[id]??={value:'WEB'},message:()=>{},invalidate:()=>calls.push('invalidate'),switchMode:v=>calls.push(v),waitNavigationStopped:async()=>calls.push('wait-zero-release'),api:async(p)=>{calls.push(p);return{};}};vm.createContext(b);
vm.runInContext('async '+fn('beginRelocation')+'\nasync '+fn('changeNavigationClient'),b);
(async()=>{
 await b.beginRelocation();assert.deepEqual(calls,['/api/v1/stop','wait-zero-release','initial']);assert(!state.armAcknowledged);
 calls.length=0;elements.navigationClient={value:'WEB'};await b.changeNavigationClient();assert.deepEqual(calls,['/api/v1/stop','wait-zero-release','invalidate']);assert(!state.armAcknowledged);assert.equal(state.desiredNavigationClient,'WEB');
 calls.length=0;b.waitNavigationStopped=async()=>{throw Error('STOP ACK missing');};await assert.rejects(()=>b.beginRelocation());assert.deepEqual(calls,['/api/v1/stop']);
 calls.length=0;b.waitNavigationStopped=async()=>{};b.api=async p=>{calls.push(p);throw Error('transport');};await assert.rejects(()=>b.changeNavigationClient());assert(!calls.some(p=>p.includes('/arm')||p.includes('/goal')||p.includes('/review')));
 assert(code.includes('data.planner_checked'));assert(code.includes('state.preview.path'));assert(code.includes('nav_continuation_ready'));
 console.log('PASS relocationSTOP/release barrier; modeSTOP/barrier/noautoreacquire; transport fail closed; planner path display; continuation UI.');
})().catch(e=>{console.error(e);process.exitCode=1});
