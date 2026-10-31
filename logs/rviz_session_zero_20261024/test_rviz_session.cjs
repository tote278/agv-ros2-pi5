const fs=require('fs'),vm=require('vm'),assert=require('assert');
const code=fs.readFileSync('mobile_app/web_control/app.js','utf8');
function fn(name){const start=code.indexOf('function '+name+'(');assert(start>=0,'missing '+name);let i=code.indexOf('{',start)+1,d=1;for(;d;i++){if(code[i]==='{')d++;if(code[i]==='}')d--;}return code.slice(start,i);}
const e={},calls=[],socket={readyState:1,close:()=>calls.push('close')};
const state={armSending:false,executing:false,confirmPending:false,ws:socket,previewGeneration:1,status:{control:{connection_id:'current',command_epoch:4,command_mux:{active_source:'NAV2'}}}};
const box={state,$:id=>e[id]??={checked:true,close:()=>calls.push('modal-close')},WebSocket:{OPEN:1},webNavigationOnly:true,navigationAuthority:()=>({accepted:true}),message:()=>{},updateConfirmation:()=>{},updateStatus:()=>{},preview:async()=>calls.push('preview'),pointFromFields:()=>({}),openConfirmation:async()=>calls.push('modal'),refreshConfirmation:async()=>{calls.push('dialog-preflight');state.confirmGate={ready:true};},api:async(path)=>{calls.push(path);return{ready:true,armed:true,message:'TEST_ONLY'};},releaseWeb:async()=>calls.push('release'),stopManual:()=>calls.push('manual-zero')};
vm.createContext(box);vm.runInContext('async '+fn('armControl')+'\nasync '+fn('pauseForFocusLoss'),box);
(async()=>{
 await box.armControl(false);assert.deepEqual(calls,['/api/v1/nav/readiness?preflight=true','/api/v1/control/arm']);assert(state.armAcknowledged);
 calls.length=0;e.armPhysicalCheck.checked=false;await assert.rejects(()=>box.armControl(false));assert.equal(calls.length,0);e.armPhysicalCheck.checked=true;
 box.api=async p=>{calls.push(p);return{ready:false,code:'TEST_DENIED',armed:false};};await assert.rejects(()=>box.armControl(false));assert.deepEqual(calls,['/api/v1/nav/readiness?preflight=true']);assert(!state.armAcknowledged);
 calls.length=0;box.api=async p=>{calls.push(p);return{ready:true,armed:false};};await assert.rejects(()=>box.armControl(false));assert(!state.armAcknowledged);
 calls.length=0;await box.pauseForFocusLoss();assert(!calls.includes('release'),'switching to RViz must not release valid NAV2');assert(!calls.some(x=>x.includes('/nav/goal')||x.includes('/arm')||x.includes('activity')));
 calls.length=0;state.status.control.command_mux.active_source='WEB';await box.pauseForFocusLoss();assert(calls.includes('release'),'manual safety unchanged');
 calls.length=0;state.status.control.command_mux.active_source='NAV2';box.navigationAuthority=()=>({accepted:false});await box.pauseForFocusLoss();assert(calls.includes('release'));
 assert(code.includes('window.addEventListener("pagehide"'));
 console.log('PASS7: main ARM noGoal/modal; checkbox; readiness rejection; ARM rejection; RViz focus retains NAV2; manual focus releases; invalid session cannot persist.');
})().catch(e=>{console.error(e);process.exitCode=1;});
