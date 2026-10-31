'use strict';
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync('mobile_app/web_control/app.js','utf8');
function extract(name){const start=src.search(new RegExp('  (?:async )?function '+name+'\\('));assert(start>=0,'Missing '+name);return src.slice(start,src.indexOf('\n  }',start)+4);}
const mapsha='023bf021cc5207477217d5121ca83a973fb4b070c9f4623bd8eb54c5554264ec';
let groups=0;
(async()=>{
 const context={map_sha256:mapsha};const ctx={};vm.createContext(ctx);
 vm.runInContext(extract('reusableNavigationEvidence'),ctx);
 const known=ctx.reusableNavigationEvidence(context);
 assert(known.map_environment_verified.accepted);assert.equal(known.map_environment_verified.sha256,'76778620f0cf98c452c92af5ee85e4fb9c19ff1ee67244f4ea59aa8ec5a9bced');
 assert.equal(known.physical_cutoff_verified.accepted,false);assert.equal(known.physical_cutoff_verified.sha256,'fba7c892b4b04a065f53f4c2a64a8e7f99fc5f96af58e48ff444e898ad9d6b5a');
 assert(!ctx.reusableNavigationEvidence({map_sha256:'changed'}).map_environment_verified);groups++;
 const fields={},get=id=>fields[id]??=( {value:'',checked:false,textContent:'',disabled:false} );
 get('navigationApprovalConfirmed').checked=true;get('navigationOperator').value='totet';
 const keys=['map_environment_verified','physical_cutoff_verified','odometry_validated','stop_under_load_verified','costmap_obstacle_verified','supervised_navigation_trial'];
 for(const k of keys){get('navCheck_'+k).checked=true;get('navPath_'+k).value='/TEST_ONLY_EVIDENCE';get('navSha_'+k).value='a'.repeat(64);}
 const calls=[],order=[];let getCount=0;
 const c={...context,context:{host_boot_id:'TEST_BOOT'},navigation_session_id:'b'.repeat(32),client_sha256:'c'.repeat(64)};
 const s={state:{status:{control:{command_epoch:9}}},navigationReviewPending:false,navigationReviewContext:{...c,context:{host_boot_id:'OLD_CONTEXT'}},navigationCheckLabels:Object.fromEntries(keys.map(k=>[k,k])),number:()=>120,$:get,message:()=>{},selectCommandSource:async x=>order.push('SELECT:'+x),api:async(path,body)=>{calls.push([path,body]);order.push(body?'SIGN':'CONTEXT');if(!body){getCount++;return c;}return{ok:true,message:'ISSUED_TEST_ONLY'};}};
 vm.createContext(s);vm.runInContext(extract('reusableNavigationEvidence')+'\n'+extract('loadNavigationContext')+'\n'+extract('issueNavigationReview'),s);
 await s.issueNavigationReview();assert.deepEqual(order,['CONTEXT','SIGN','SELECT:NAV2']);assert.equal(calls[1][1].context.context.host_boot_id,'TEST_BOOT');assert.equal(getCount,1);assert.equal(get('navigationApprovalConfirmed').checked,false);assert.equal(s.navigationReviewPending,false);assert(!calls.some(x=>/\/arm|\/goal/.test(x[0])));groups++;
 // Missing actual measurement never signs or selects, even with historical map/cutoff paths.
 get('navigationApprovalConfirmed').checked=true;get('navCheck_odometry_validated').checked=false;calls.length=0;order.length=0;
 await assert.rejects(s.issueNavigationReview(),/PENDING/);assert(!order.includes('SIGN'));assert(!order.includes('SELECT:NAV2'));groups++;
 get('navCheck_odometry_validated').checked=true;get('navigationApprovalConfirmed').checked=false;
 await assert.rejects(s.issueNavigationReview(),/operator/);assert.equal(s.navigationReviewPending,false);groups++;
 get('navigationApprovalConfirmed').checked=true;order.length=0;s.api=async(path,body)=>{order.push(body?'SIGN':'CONTEXT');if(body)throw Error('NAVIGATION_EVIDENCE_REJECTED');return c;};
 await assert.rejects(s.issueNavigationReview(),/NAVIGATION_EVIDENCE_REJECTED/);assert(!order.includes('SELECT:NAV2'));assert.equal(s.navigationReviewPending,false);groups++;
 // Two clicks share no pending sign/select or ARM request.
 let unblock;s.api=async(path,body)=>{order.push(body?'SIGN':'CONTEXT');if(!body)return new Promise(r=>unblock=()=>r(c));return {message:'ISSUED'};};order.length=0;
 const first=s.issueNavigationReview();await Promise.resolve();await s.issueNavigationReview();assert.equal(order.filter(x=>x==='CONTEXT').length,1);unblock();await first;assert.equal(order.filter(x=>x==='SIGN').length,1);assert.equal(order.filter(x=>x==='SELECT:NAV2').length,1);groups++;
 // Prefill immutable references only; no overwrite operator evidence/no invented checks.
 for(const k of keys){get('navPath_'+k).value='';get('navSha_'+k).value='';get('navCheck_'+k).checked=false;}
 s.api=async()=>c;await s.loadNavigationContext();assert.equal(get('navCheck_map_environment_verified').checked,true);assert.equal(get('navCheck_physical_cutoff_verified').checked,false);assert.equal(get('navCheck_odometry_validated').checked,false);assert(get('navPath_physical_cutoff_verified').value.includes('approved_operator_review'));
 get('navPath_physical_cutoff_verified').value='/OPERATOR_CUSTOM';get('navSha_physical_cutoff_verified').value='d'.repeat(64);await s.loadNavigationContext();assert.equal(get('navPath_physical_cutoff_verified').value,'/OPERATOR_CUSTOM');groups++;
 // A different map invalidates reused map acceptance, never carrying a prior map PASS.
 s.api=async()=>({...c,map_sha256:'changed'});await s.loadNavigationContext();assert.equal(get('navCheck_map_environment_verified').checked,false);assert.equal(get('navPath_map_environment_verified').value,'');groups++;
 // Unchecking a reused acceptance is respected when refreshing the same context.
 s.api=async()=>c;await s.loadNavigationContext();get('navCheck_map_environment_verified').checked=false;await s.loadNavigationContext();assert.equal(get('navCheck_map_environment_verified').checked,false);groups++;
 // Lost PIN/connection never creates a receipt or selects a source, and pending clears.
 get('navigationApprovalConfirmed').checked=true;s.api=async()=>{throw Error('AUTH_REQUIRED');};order.length=0;
 await assert.rejects(s.issueNavigationReview(),/AUTH_REQUIRED/);assert.equal(s.navigationReviewPending,false);assert(!order.includes('SELECT:NAV2'));groups++;
 const html=fs.readFileSync('mobile_app/web_control/index.html','utf8');assert(html.includes('KÝ REVIEW &amp; NHẬN QUYỀN NAV2'));assert(src.includes("$('navigationIssue').onclick=run(issueNavigationReview)"));
 console.log('PASS '+groups+' focused groups: current-map reuse, cutoff-reference only, fresh context, single sign/select, missing physical evidence refused, issuer errors retained, no ARM/Goal, no duplicate submit.');
})().catch(e=>{console.error(e);process.exit(1);});
