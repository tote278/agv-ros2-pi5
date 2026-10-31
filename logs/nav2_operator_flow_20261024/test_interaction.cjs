const fs=require('fs'),vm=require('vm'),assert=require('assert');const code=fs.readFileSync(process.argv[2],'utf8');
function fn(name){const start=code.indexOf('function '+name+'(');assert(start>=0);let i=code.indexOf('{',start)+1,d=1;for(;d;i++){if(code[i]==='{')d++;if(code[i]==='}')d--;}return code.slice(start,i);}
let at=10000,hidden=false,focused=true,accepted=true,wait;const calls=[];
const state={token:'TEST_ONLY',ws:{readyState:1},status:{control:{connection_id:'operator',command_epoch:4}}};
const box={state,document:{get hidden(){return hidden},hasFocus:()=>focused},WebSocket:{OPEN:1},navigationAuthority:()=>({accepted}),performance:{now:()=>at},navigationActivityAt:-Infinity,navigationActivityPending:false,navigationActivitySequence:0,message:()=>{},api:async(path,body)=>{calls.push({path,body});}};vm.createContext(box);vm.runInContext('async '+fn('recordNavigationInteraction'),box);
const real={isTrusted:true,target:{closest:q=>q==='#mapCanvas'?{}:null}};
(async()=>{
await box.recordNavigationInteraction({...real,isTrusted:false});assert.equal(calls.length,0);
await box.recordNavigationInteraction(real);assert.equal(calls.length,1);
for(let i=1;i<=6;i++){at+=10000;await box.recordNavigationInteraction(real);}assert.equal(calls.length,7);assert(calls.every(c=>c.path==='/api/v1/navigation/activity'&&c.body.kind==='MAP_INTERACTION'));
const count=calls.length;at+=1000;await box.recordNavigationInteraction(real);assert.equal(calls.length,count);
at+=10000;hidden=true;await box.recordNavigationInteraction(real);hidden=false;focused=false;await box.recordNavigationInteraction(real);focused=true;accepted=false;await box.recordNavigationInteraction(real);accepted=true;state.ws.readyState=3;await box.recordNavigationInteraction(real);state.ws.readyState=1;state.token=null;await box.recordNavigationInteraction(real);assert.equal(calls.length,count);
console.log('PASS trusted-only60s; throttle; hidden/blur/revoke/disconnected/loggedout deny; no ARM/Goal/receipt');
})().catch(e=>{console.error(e);process.exitCode=1;});
