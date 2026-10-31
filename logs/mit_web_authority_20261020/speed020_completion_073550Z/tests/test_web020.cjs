const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync(process.argv[2],'utf8');
const f=src.slice(src.indexOf('  async function startManual('),src.indexOf('  async function stopManual('));
(async()=>{
 for(const [direction,v,w,cap] of [['forward',.2,0,.2],['back',-.03,0,.2],['left',0,.15,.2],['right',0,-.15,.2],['forward',.1,0,.1]]){
  const sent=[],state={driveGeneration:0,status:{control:{command_mux:{available:true,active_source:'WEB',command_limits:{linear_m_s:cap,reverse_m_s:.03,angular_rad_s:.15}}},nav_state:'IDLE'}};
  const ctx={state,stopManual:async()=>{},canCommand:()=>true,number:n=>.8,$:()=>({textContent:''}),api:async(path,body)=>sent.push({path,body}),boundManual:x=>x,message:()=>{},setTimeout:()=>1};
  vm.createContext(ctx);vm.runInContext(f,ctx);await ctx.startManual({classList:{add:()=>{}}},direction,()=>true);await Promise.resolve();
  assert.equal(sent[0].body.linear,v);assert.equal(sent[0].body.angular,w);
 }
 assert(src.includes("command_profile:'WEB_MAPPING_020_V1'"));
 console.log('6 JS groups PASS: exact forward/reverse/yaw, old grant cap, versioned acquisition');
})().catch(e=>{console.error(e);process.exit(1)});
