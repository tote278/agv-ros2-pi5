// Synthetic JS only; no browser, fetch, ROS or motion.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const source=fs.readFileSync(process.argv[2],'utf8');
const fragment=source.slice(source.indexOf('  let webMotionSequence='),source.indexOf('  async function armControl('));
const calls=[];
const context={state:{token:'TEST_ONLY',armAcknowledged:false,status:{control:{connection_id:'server-id',command_epoch:7}}},
 api:async(path,body)=>{calls.push([path,body]);return {phase:'RELEASING'}},
 stopManual:async()=>calls.push(['ZERO']),message:()=>{}};
vm.createContext(context);vm.runInContext(fragment+';globalThis.subject={boundManual,acquireWeb,releaseWeb};',context);
(async()=>{
 assert.equal(calls.length,0);
 const a=context.subject.boundManual({linear:0}),b=context.subject.boundManual({linear:0});
 assert.equal(a.connection_id,'server-id');assert.equal(a.command_epoch,7);assert.equal(b.sequence,a.sequence+1);
 await context.subject.acquireWeb();assert.equal(calls.length,1);assert.equal(calls[0][1].action,'acquire');
 await context.subject.acquireWeb();assert.equal(calls.length,1); // no duplicate pending acquire
 await context.subject.releaseWeb();assert.equal(calls[1][0],'ZERO');assert.equal(calls[2][1].action,'release');
 assert.equal(context.state.armAcknowledged,false);
 assert.ok(!calls.some(x=>x[0].includes('/arm') || (x[1]&&x[1].linear)));
 console.log('WEB_CLIENT: 5 targeted assertions/groups PASS; no browser lifecycle claim');
})().catch(e=>{console.error(e);process.exitCode=1});
