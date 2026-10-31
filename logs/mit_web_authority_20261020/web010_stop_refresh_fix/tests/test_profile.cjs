const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync('mobile_app/web_control/app.js','utf8');
function rig(speed='.10'){
 const field={value:speed},calls=[],messages=[],answers=[];
 const ctx={state:{token:'TEST_ONLY',status:{control:{connection_id:'LINK',command_epoch:7,command_mux:{command_limits:{linear_m_s:.2}}}}},
 webClaimed:false,webClaimedSource:'WEB',$:()=>field,number:()=>Number(field.value),fmt:n=>n.toFixed(2),message:x=>messages.push(x),confirm:q=>{calls.push({confirm:q});return answers.shift()},
 api:async(p,b)=>{calls.push({p,b});return{};}};
 vm.createContext(ctx);vm.runInContext(src.slice(src.indexOf('  let webSpeed020Requested='),src.indexOf('  async function armControl(')),ctx);
 return {ctx,field,calls,messages,answers};
}
(async()=>{
 for(const speed of ['0.03','0.10','0.20']){
  const {ctx,field,calls,messages}=rig(speed);await ctx.acquireWeb();
  assert.equal(calls[0].b.command_profile,'WEB_MAPPING_010_V1');assert(Number(field.value)<=.1);
  assert(messages.some(x=>x.includes('WEB_MAPPING_010_V1')));
  ctx.webClaimed=false;await ctx.acquireWeb();assert.equal(calls[1].b.command_profile,'WEB_MAPPING_010_V1');
 }
 // Explicit high-speed intent is never downgraded without operator consent.
 for(const agreed of [false,true]){
  const {ctx,calls,answers,field}=rig('.20');vm.runInContext('webSpeed020Requested=true',ctx);
  answers.push(agreed);ctx.api=async(p,b)=>{calls.push({p,b});if(b.command_profile==='WEB_MAPPING_020_V1')throw Object.assign(Error('Review required'),{code:'SPEED020_REVIEW_REQUIRED'});return{}};
  if(agreed)await ctx.acquireWeb();else await assert.rejects(()=>ctx.acquireWeb(),/Review required/);
  const requests=calls.filter(x=>x.b);assert.equal(requests[0].b.command_profile,'WEB_MAPPING_020_V1');
  assert.equal(requests.length,agreed?2:1);assert.equal(ctx.webClaimed,agreed);
  if(agreed){assert.equal(requests[1].b.command_profile,'WEB_MAPPING_010_V1');assert.equal(field.value,'0.10')}
 }
 const {ctx,calls}=rig('.20');vm.runInContext('webSpeed020Requested=true;resetWebSpeedRequest()',ctx);await ctx.acquireWeb();
 assert.equal(calls[0].b.command_profile,'WEB_MAPPING_010_V1');
 assert(src.includes("event.isTrusted && number('linearSpeed')>.10"));
 assert(src.includes("if(event.persisted)resetWebSpeedRequest()"));
 assert(!calls.some(x=>x.p?.includes('/arm') || x.p?.includes('/teleop')));
 console.log('PASS: explicit WEB010, restored .20/KEYBOARD .20 isolated, reacquire010, explicit020 review deny, consent-only010 fallback, no ARM/motion');
})().catch(e=>{console.error(e);process.exit(1)});
