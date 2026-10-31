const fs=require('fs'),vm=require('vm'),assert=require('assert');const code=fs.readFileSync(process.argv[2]||'mobile_app/web_control/app.js','utf8');
function fn(name){const start=code.indexOf('function '+name+'(');assert(start>=0,name);let i=code.indexOf('{',start)+1,d=1;for(;d;i++){if(code[i]==='{')d++;if(code[i]==='}')d--;}return code.slice(start,i);}
const el={},calls=[],state={armSending:false,preview:{kind:'goal',valid:true},status:{control:{connection_id:'TEST',command_epoch:5,web_authority:{source:'NAV2',owned:true,ready:true,phase:'READY'}}}};
const box={state,$:id=>el[id]??={checked:false},webNavigationOnly:true,navigationAuthority:()=>({accepted:true}),openConfirmation:async()=>{calls.push('modal');},preview:async()=>calls.push('preview'),pointFromFields:()=>({x:1,y:1}),message:()=>{},navigationReviewPending:false,switchMode:()=>calls.push('goal-mode'),api:async(path)=>{calls.push(path);if(path==='/api/v1/control/state')return{web_authority:state.status.control.web_authority};throw Error('unexpected signing/ARM request '+path);},loadNavigationContext:async()=>{throw Error('should not re-sign valid owner');}};
vm.createContext(box);vm.runInContext('async '+fn('armControl')+'\nasync '+fn('issueNavigationReview'),box);
(async()=>{
 await box.armControl(false);assert.deepEqual(calls,['modal'],'main button must open Goal confirmation before ARM');
 calls.length=0;await box.issueNavigationReview();assert.deepEqual(calls,['/api/v1/control/state','goal-mode']);
 state.status.control.web_authority={source:'NAV2',owned:true,ready:false,phase:'WAIT_SELECT'};calls.length=0;await box.issueNavigationReview();assert.deepEqual(calls,['/api/v1/control/state']);
 console.log('PASS main-button opens modal/no ARM; selected owner no signing; pending owner waits');
})().catch(e=>{console.error(e);process.exitCode=1;});
