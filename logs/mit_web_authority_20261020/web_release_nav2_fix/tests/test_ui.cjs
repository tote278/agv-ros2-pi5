const fs=require('fs'),vm=require('vm'),assert=require('assert');const src=fs.readFileSync('mobile_app/web_control/app.js','utf8');
(async()=>{
 const calls=[],msgs=[],field={value:'.10',textContent:'',classList:{add(){},remove(){}}};
 const state={driveGeneration:0,armAcknowledged:true,status:{control:{connection_id:'LINK',command_epoch:1,command_mux:{active_source:'WEB',available:true,command_limits:{linear_m_s:.1,reverse_m_s:.03,angular_rad_s:.15}}},nav_state:'IDLE'}};
 const ctx={state,$:()=>field,number:id=>id==='angularSpeed'?.15:.1,canCommand:()=>true,canRefreshWebStop:()=>false,message:x=>msgs.push(x),setTimeout:()=>1,clearTimeout:()=>{},api:async(p,b)=>{calls.push({p,b});return{}},boundManual:x=>x};vm.createContext(ctx);
 vm.runInContext(src.slice(src.indexOf('  async function startManual('),src.indexOf('  function run(')),ctx);
 for(const dir of ['forward','left','forward']){await ctx.startManual(field,dir,()=>true);await Promise.resolve();await ctx.stopManual();assert.equal(state.armAcknowledged,true)}
 assert(calls.some(x=>x.b.linear>.0));assert(calls.some(x=>x.b.angular>.0));assert.deepEqual(calls.at(-1).b,{linear:0,angular:0});
 assert(calls.every(x=>x.p==='/api/v1/teleop'),'pointer release must not source-release/prioritySTOP');
 // A normal ACK refresh preserves ARM only when server confirms it; no replay.
 let prepareCalls=0;ctx.api=async()=>{prepareCalls++;return {requires_arm:false,armed:true,message:'NEW_INPUT'}};
 vm.runInContext(src.slice(src.indexOf('  async function prepareNewStart('),src.indexOf('  function updateConfirmation(')),ctx);
 await ctx.prepareNewStart();assert.equal(state.armAcknowledged,true);assert.equal(prepareCalls,1);
 // Real source-switch function: wait NONE/new epoch, no ARM/Goal.
 const switchCalls=[],replies=[{command_epoch:1,web_authority:{owned:true,phase:'READY',ready:true,source:'WEB'}},{command_epoch:2,web_authority:{phase:'RELEASING'}},{command_epoch:3,web_authority:{phase:'NONE'}}];
 const sw={state:{status:{control:{connection_id:'LINK',command_epoch:1}},armAcknowledged:true},webClaimed:true,webClaimedSource:'WEB',stopManual:async()=>switchCalls.push('ZERO'),message:()=>{},setTimeout:f=>f(),acquireWeb:async()=>{},api:async(p,b)=>{switchCalls.push({p,b});return p.endsWith('/state')?replies.shift():{}},$:()=>({})};vm.createContext(sw);
 vm.runInContext(src.slice(src.indexOf('  async function selectCommandSource('),src.indexOf("  $('selectCommandSource').onclick=")),sw);
 await sw.selectCommandSource('NAV2');const nav=switchCalls.find(x=>x.b?.source==='NAV2');assert(nav);assert.equal(nav.b.command_epoch,3);
 assert(switchCalls.findIndex(x=>x.b?.action==='release')<switchCalls.indexOf(nav));assert.equal(sw.state.armAcknowledged,false);
 assert(!switchCalls.some(x=>x.p?.endsWith('/arm') || x.p?.endsWith('/goal')));
 sw.api=async()=>({command_epoch:4,web_authority:{owned:false,phase:'READY',source:'WEB'}});
 await assert.rejects(()=>sw.selectCommandSource('NAV2'),/không cướp/);
 sw.api=async()=>({command_epoch:5,armed:true,arm_owned:true,web_authority:{owned:true,phase:'READY',ready:true,source:'WEB',armed:true}});
 await sw.selectCommandSource('WEB');assert.equal(sw.state.armAcknowledged,true,'already-selected source must retain confirmed ARM');
 // Cancel/leave of an OLD button cannot stop a newly held direction.
 assert(src.includes('if(!pressed)return;pressed=false;if(!state.driveButton || state.driveButton===b)stopManual()'));
 assert(src.includes('if(generation===state.driveGeneration){message(error.message);stopManual();}'));
 assert(src.includes('if(state.driveRequest===request)state.driveRequest=null'));
 const html=fs.readFileSync('mobile_app/web_control/index.html','utf8');for(const id of ['manualMode','navigationMode','releaseAuthority','navigationAcceptance','navigationChecks','navigationApprovalConfirmed'])assert(html.includes(`id="${id}"`));
 assert(!src.includes("check.checked=true"));assert(src.includes("command_profile:'NAV2_EXISTING_V1'"));
 console.log('PASS: forward/release/left/release/forward uses ZERO only, ARM retained; ACK continuation needs new input; WEB->NONE->NAV2 newest epoch; competing owner denied; old pointer/request cannot stop new direction; six evidence checks default false; no auto ARM/Goal');
})().catch(e=>{console.error(e);process.exit(1)});
