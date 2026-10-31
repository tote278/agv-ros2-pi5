const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync('mobile_app/web_control/app.js','utf8');
(async()=>{
 const calls=[],messages=[],state={status:{control:{command_mux:{active_source:'WEB',available:true,command_limits:{linear_m_s:.1,reverse_m_s:.03,angular_rad_s:.15}},connection_id:'LINK',command_epoch:1},nav_state:'IDLE'},armAcknowledged:true};
 const ctx={state,api:async(p,b)=>{calls.push({p,b});return {message:'Fresh ACK; ARM and new input'}},message:x=>messages.push(x),stopManual:async()=>{},canCommand:()=>true,canRefreshWebStop:()=>true,number:()=>.03,$:()=>({}),setTimeout:()=>{throw Error('No replay timer allowed')}};vm.createContext(ctx);
 vm.runInContext(src.slice(src.indexOf('  async function prepareNewStart('),src.indexOf('  function updateConfirmation(')),ctx);
 vm.runInContext(src.slice(src.indexOf('  async function startManual('),src.indexOf('  async function stopManual(')),ctx);
 await ctx.startManual({},'forward',()=>true);
 assert.deepEqual(calls.map(x=>x.p),['/api/v1/control/web_authority']);assert.equal(calls[0].b.action,'prepare');assert(!state.armAcknowledged);assert.equal(state.driveButton,undefined);assert(messages[0].includes('ARM'));
 calls.length=0;await ctx.startManual({},'forward',()=>false);assert.equal(calls.length,0,'released input cannot trigger prepare or velocity');
 // Source-change handler must await confirmed NONE and newest epoch before NAV2 selection.
 let handler;const selects=[],gateReplies=[{web_authority:{phase:'RELEASING'},command_epoch:2},{web_authority:{phase:'NONE'},command_epoch:3}];
 const nav={state:{status:{control:{command_epoch:1},mode:'NAVIGATION'},armAcknowledged:true},webClaimed:true,webClaimedSource:'WEB',stopManual:async()=>{},releaseWeb:async()=>{selects.push('RELEASE')},$:()=>({value:'NAV2'}),run:f=>f,message:()=>{},setTimeout:f=>f(),api:async(p,b)=>{selects.push({p,b});return p.endsWith('/state')?gateReplies.shift():{}}};
 const button={};nav.$=()=>button;button.value='NAV2';vm.createContext(nav);
 vm.runInContext(src.slice(src.indexOf('  $("selectCommandSource").onclick='),src.indexOf('  $("pauseSequence").onclick=')),nav);await button.onclick();
 const chosen=selects.find(x=>x.p==='/api/v1/control/source');assert(chosen);assert.equal(chosen.b.source,'NAV2');assert.equal(chosen.b.command_epoch,3);assert.equal(selects[0],'RELEASE');
 const goalText=src.slice(src.indexOf('  async function execute('),src.indexOf('  async function startManual('));assert(goalText.includes("active_source!=='NAV2'"));assert(goalText.includes('prepareNewStart();await refreshConfirmation();return'));
 assert(src.includes('manualDetails.open=true'));
 console.log('STALE -> prepare only/no replay/no ARM; release input; WEB->NAV2 barrier/current epoch; Goal source separation; visible manual controls: PASS');
})().catch(e=>{console.error(e);process.exit(1)});
{
 const line=src.split('\n').find(x=>x.includes("const reasons=item.code==='ARM_MOTION'"));
 const ctx={item:{code:'ARM_MOTION',state:'PASS',reasons:['old start proof']}};vm.createContext(ctx);vm.runInContext(line+'globalThis.shown=reasons',ctx);assert.equal(ctx.shown.length,0,'active ARM PASS must not display a stale pre-ARM blocker; start proof has its own row');
 console.log('ARM permission and next-start proof display separated: PASS');
}

assert(src.includes("state.executing || state.confirmPending"));
assert(src.includes("state.executing || state.confirmPending || !sessionOpen"));
console.log("ARM disabled while long preflight is pending: PASS");
