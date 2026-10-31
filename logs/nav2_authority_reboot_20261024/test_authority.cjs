const fs=require('fs'),vm=require('vm'),assert=require('assert');
const code=fs.readFileSync(process.argv[2]||'mobile_app/web_control/app.js','utf8');
function fn(name){const start=code.indexOf('function '+name+'(');assert(start>=0);let i=code.indexOf('{',start)+1,d=1;for(;d;i++){if(code[i]==='{')d++;if(code[i]==='}')d--;}return code.slice(start,i);}
const el={},calls=[],socket={readyState:1},state={status:{control:{connection_id:'new',command_epoch:2}},ws:socket,previewGeneration:2,armSending:false};
const box={state,webNavigationOnly:true,WebSocket:{OPEN:1},navigationAuthority:()=>({accepted:true}),$:id=>el[id]??={checked:true},message:()=>{},updateConfirmation:()=>{},updateStatus:()=>{},refreshConfirmation:async()=>{calls.push('preflight');state.confirmGate={ready:true};},api:async(path)=>{calls.push(path);return{message:'mock'};},invalidate:()=>{calls.push('invalidate');state.preview=null;},webClaimed:true,navigationReviewContext:{old:true}};
vm.createContext(box);vm.runInContext('async '+fn('armControl')+'\n'+fn('reconcileNavigationSession'),box);
(async()=>{
await box.armControl(true);assert.deepEqual(calls,['preflight','/api/v1/control/arm']);assert(state.armAcknowledged);
calls.length=0;box.refreshConfirmation=async()=>{calls.push('preflight');state.confirmGate={ready:false};};await assert.rejects(()=>box.armControl(true));assert.deepEqual(calls,['preflight']);assert(!state.armAcknowledged);
calls.length=0;box.refreshConfirmation=async()=>{state.previewGeneration++;state.confirmGate={ready:true};};await assert.rejects(()=>box.armControl(true));assert.equal(calls.length,0);
const ready={control:{connection_id:'a',session_authenticated:true,web_authority:{owned:true,phase:'READY'}}};
for(const next of [{control:{connection_id:'b'}},{control:{connection_id:'a',session_authenticated:false}},{control:{...ready.control,web_authority:{owned:true,phase:'RELEASING'}}}]){state.preview={};box.reconcileNavigationSession(ready,next);assert.equal(state.preview,null);assert(!state.armAcknowledged);assert(!box.webClaimed);assert.equal(box.navigationReviewContext,null);}
state.preview={};box.reconcileNavigationSession(ready,ready,true);assert.equal(state.preview,null);
state.preview={id:'keep'};box.reconcileNavigationSession(ready,{control:{...ready.control,web_authority:{owned:true,phase:'WAIT_STOP_REFRESH'}}});assert.equal(state.preview.id,'keep');
assert(!calls.some(x=>String(x).includes('goal')));console.log('PASS 8 scenarios: preflight before ARM; failure/stale blocks ARM; session/revoke/reboot fences; prepare retains preview; no Goal/sign/acquire');
})().catch(e=>{console.error(e);process.exitCode=1;});
