const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync('mobile_app/web_control/app.js','utf8');
(async()=>{
 for(const [speed,expected] of [[.10,'WEB_MAPPING_010_V1'],[.20,'WEB_MAPPING_020_V1']]){
  const sent=[],state={token:'MOCK',status:{mode:'NAVIGATION',control:{connection_id:'ID',command_epoch:1}}};
  const ctx={state,webClaimed:false,webClaimedSource:'WEB',number:()=>speed,api:async(p,b)=>sent.push(b),message:()=>{}};vm.createContext(ctx);
  vm.runInContext(src.slice(src.indexOf('  async function acquireWeb('),src.indexOf('  async function armControl(')),ctx);await ctx.acquireWeb();assert.equal(sent[0].command_profile,expected);
 }
 for(const source of ['KEYBOARD','NAV2']){
  const state={armSending:false,executing:false,status:{mode:'NAVIGATION',control:{command_mux:{active_source:source},connection_id:'ID',command_epoch:1}},previewGeneration:1,ws:{readyState:1}};
  const calls=[],ctx={state,$:()=>({checked:true,textContent:''}),updateConfirmation:()=>{},updateStatus:()=>{},api:async(p,b)=>{calls.push(p);return p.endsWith('/state')?{web_authority:{ready:false,phase:'NONE'}}:{message:'MOCK_ARM'}},WebSocket:{OPEN:1},message:()=>{}};vm.createContext(ctx);
  vm.runInContext(src.slice(src.indexOf('  async function armControl('),src.indexOf('  function consume(')),ctx);await ctx.armControl();assert(calls.includes('/api/v1/control/arm'));
 }
 console.log('4 UI source/profile regression cases PASS');
})().catch(e=>{console.error(e);process.exit(1)});
