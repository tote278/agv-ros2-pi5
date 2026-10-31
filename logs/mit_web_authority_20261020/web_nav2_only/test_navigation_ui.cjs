'use strict';
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync('mobile_app/web_control/app.js','utf8');
function extract(name){const re=new RegExp('  (?:async )?function '+name+'\\('),start=source.search(re);assert(start>=0,name);return source.slice(start,source.indexOf('\n  }',start)+4);}
function load(name,ctx){vm.runInNewContext(extract(name)+`;globalThis.testFunction=${name};`,ctx);return ctx.testFunction;}
let groups=0;
(async()=>{
 const authority=load('navigationAuthority',{});
 const valid={ros_ready:true,robot_safety:{fresh:true,status:{manual_approval:{scope:'NAVIGATION_SUPERVISED',authorized:true}}},control:{session_authenticated:true,command_mux:{available:true,phase:'SELECTED',active_source:'NAV2',graph_errors:[]},web_authority:{source:'NAV2',owned:true,ready:true}}};
 assert.equal(authority(valid).accepted,true);
 for(const [modify,code] of [
 [s=>s.control.session_authenticated=false,'PIN_SESSION_REQUIRED'],
 [s=>s.robot_safety.fresh=false,'NAVIGATION_TELEMETRY_NOT_READY'],
 [s=>s.robot_safety.status.manual_approval.scope='WEB_MANUAL_SESSION','NAVIGATION_REVIEW_REQUIRED'],
 [s=>s.control.command_mux.active_source='KEYBOARD','NAVIGATION_SOURCE_BUSY'],
 [s=>s.control.command_mux.phase='WAIT_ACCEPT','NAVIGATION_SOURCE_NOT_SELECTED'],
 [s=>s.control.web_authority.owned=false,'NAVIGATION_OWNER_NOT_CONFIRMED'],
 [s=>s.robot_safety.status.manual_approval.authorized=false,'NAVIGATION_REVIEW_REQUIRED']]){
 const s=structuredClone(valid);modify(s);assert.equal(authority(s).accepted,false);assert.equal(authority(s).code,code);
 } groups++;
 const forbidden=()=>{throw new Error('Manual transport invoked');};
 await load('startManual',{webNavigationOnly:true,stopManual:forbidden,api:forbidden})({},'forward',()=>true);groups++;
 const calls=[],ui={navigationAcceptance:{},navigationAuthorityReason:{}};
 const state={armAcknowledged:false,status:{control:{command_epoch:1,connection_id:'test'}}};
 let gate={command_epoch:2,web_authority:{phase:'NONE'}};
 const ctx={state,stopManual:async()=>{},api:async(path,body)=>{calls.push([path,body]);return gate;},message:()=>{},$:id=>ui[id],acquireWeb:forbidden,setTimeout,webClaimed:false,webClaimedSource:null};
 const select=load('selectCommandSource',ctx);
 await select('NAV2');
 assert.deepEqual(calls.map(x=>x[0]),['/api/v1/control/state','/api/v1/control/source']);
 assert.equal(calls[1][1].source,'NAV2');assert.equal(calls[1][1].command_epoch,2);assert.equal(state.armAcknowledged,false);groups++;
 calls.length=0;gate={command_epoch:2,web_authority:{phase:'READY',owned:false,source:'WEB'}};
 await assert.rejects(select('NAV2'),/Client khác/);assert.equal(calls.length,1);groups++;
 calls.length=0;gate={command_epoch:2,web_authority:{phase:'READY',owned:true,source:'WEB'}};
 ctx.api=async(path,body)=>{calls.push([path,body]);if(path.endsWith('web_authority'))return {};if(path.endsWith('/source'))return {};return calls.length===1?gate:{command_epoch:3,web_authority:{phase:'NONE'}};};
 await select('NAV2');assert.equal(calls[1][1].action,'release');assert.equal(calls.at(-1)[1].source,'NAV2');assert.equal(calls.at(-1)[1].command_epoch,3);groups++;
 let reviewed=0;calls.length=0;ctx.loadNavigationContext=async()=>reviewed++;
 ctx.api=async(path,body)=>{calls.push([path,body]);if(path.endsWith('/source')){const e=new Error('review');e.code='NAVIGATION_REVIEW_REQUIRED';throw e;}return {command_epoch:3,web_authority:{phase:'NONE'}};};
 await assert.rejects(select('NAV2'),/review/);assert.equal(reviewed,1);assert.equal(ui.navigationAcceptance.open,true);assert(!calls.some(x=>/arm|goal/.test(x[0])));groups++;
 const nodes={previewText:{},confirmPreview:{}};const previewState={previewGeneration:0};const previewCalls=[];
 const p=load('preview',{state:previewState,stopManual:async()=>{},invalidate:()=>previewState.previewGeneration++,$:id=>nodes[id],C:{normalizeYaw:x=>x},performance:{now:()=>1},mapKey:()=> 'test',api:async(path,body)=>{previewCalls.push(path);return {valid:true,points:body.points,errors:[]};},fmt:x=>String(x),updateStatus:()=>{},message:()=>{}});
 await p([{x:1,y:2,yaw_deg:0}]);assert.deepEqual(previewCalls,['/api/v1/control/preview']);assert(nodes.previewText.textContent.includes('chưa chứng minh planner có đường'));groups++;
 assert(source.includes("$('manualMode').onclick=null"));assert(source.includes('if(!webNavigationOnly)for(const b of document.querySelectorAll("[data-drive]"))'));
 const key=source.slice(source.indexOf('document.addEventListener("keydown"'),source.indexOf('document.addEventListener("keyup"'));
 assert(key.indexOf('stopManual(true)')<key.indexOf('if(webNavigationOnly)return;'));assert(key.includes('if(webNavigationOnly)return;'));
 assert(source.includes("$('navigationMode').onclick=run(()=>{$('commandSource').value='NAV2';return selectCommandSource('NAV2');});"));groups++;
 console.log(`PASS ${groups} targeted groups: NAV scope/owner/PIN/freshness, manual blocked, direct NAV2, owner conflict, release barrier, missing review, preview only, input guard. Fake transports only.`);
})().catch(e=>{console.error(e);process.exit(1);});
