// Anonymous deployed page; no source injection, PIN or command requests.
const {spawn}=require('child_process'),fs=require('fs'),assert=require('assert');
const chrome=spawn('/home/nhomtote/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell',['--no-sandbox','--disable-gpu','--remote-debugging-port=9365','--remote-allow-origins=*','--user-data-dir=/tmp/totet-dual-live-once','about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let ws,id=0,pending=new Map(),posts=[],errors=[];
async function cmd(method,params={}){let n=++id,p=new Promise((resolve,reject)=>pending.set(n,{resolve,reject}));ws.send(JSON.stringify({id:n,method,params}));return p;}
async function val(expression){const r=await cmd('Runtime.evaluate',{expression,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
(async()=>{try{
 let targets;for(let i=0;i<50;i++){try{targets=await(await fetch('http://127.0.0.1:9365/json/list')).json();if(targets.length)break;}catch{}await sleep(100);}
 ws=new WebSocket(targets[0].webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
 ws.onmessage=e=>{let m=JSON.parse(e.data);if(m.id){let p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(m.error):p.resolve(m.result);}if(m.method==='Network.requestWillBeSent'&&m.params.request.method!=='GET')posts.push(m.params.request.url);if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);};
 await cmd('Runtime.enable');await cmd('Network.enable');await cmd('Page.enable');await cmd('Page.navigate',{url:'http://127.0.0.1:8765/control'});
 for(let i=0;i<70;i++){if(await val(`document.querySelectorAll('[id^=navEvidenceStatus_]').length===6`))break;await sleep(150);}
 const rows=[];for(const width of [412,1280]){
  await cmd('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<500});await sleep(250);
  const r=await val(`({width:innerWidth,mode:document.getElementById('navigationClient').value,relocation:document.getElementById('relocateRobot').textContent,evidence:[...document.querySelectorAll('[id^=navEvidenceStatus_]')].map(e=>e.textContent),checked:[...document.querySelectorAll('[id^=navCheck_]')].some(e=>e.checked),armDisabled:document.getElementById('armControl').disabled})`);
  assert(r.evidence.length===6&&r.evidence.every(v=>v.startsWith('VALID')));assert(!r.checked&&r.armDisabled&&r.mode==='RVIZ');rows.push(r);
 }
 assert(!posts.length&&!errors.length);fs.writeFileSync('logs/web_rviz_dual_20261025/browser_live.json',JSON.stringify({rows,posts,errors,authenticated_motion_test:'NOT EXECUTED'},null,2));console.log('PASS deployed page412/1280;6VALID/noautocheck;mode/relocation controls; noJSerrors; productionPOST0.');
}finally{ws?.close();chrome.kill('SIGTERM');}})().catch(e=>{console.error(e);process.exitCode=1;});
