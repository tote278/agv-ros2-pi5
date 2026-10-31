// One read-only real page. Candidate script is instrumented only inside Chromium;
// every non-GET fetch is intercepted in-page and NEVER reaches production.
const {spawn}=require('child_process'),fs=require('fs'),assert=require('assert');
const exe='/home/nhomtote/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux-arm64/chrome-headless-shell';
const chrome=spawn(exe,['--no-sandbox','--disable-gpu','--remote-debugging-port=9341','--remote-allow-origins=*','--user-data-dir=/tmp/totet-nav-interaction-once','about:blank'],{stdio:'ignore'});
let ws,n=0,pending=new Map(),networkPosts=[],errors=[];const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function cmd(method,params={}){const id=++n;const p=new Promise((resolve,reject)=>pending.set(id,{resolve,reject}));ws.send(JSON.stringify({id,method,params}));return p;}
async function evaluate(expression){const r=await cmd('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
(async()=>{try{
 let list;for(let i=0;i<60;i++){try{list=await(await fetch('http://127.0.0.1:9341/json/list')).json();if(list.length)break;}catch{}await sleep(100);}
 ws=new WebSocket(list[0].webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
 ws.onmessage=async e=>{const v=JSON.parse(e.data);if(v.id){const p=pending.get(v.id);pending.delete(v.id);return v.error?p.reject(v.error):p.resolve(v.result);}
  if(v.method==='Network.requestWillBeSent'&&v.params.request.method!=='GET')networkPosts.push(v.params.request.url);
  if(v.method==='Runtime.exceptionThrown')errors.push(v.params.exceptionDetails);
  if(v.method==='Fetch.requestPaused'){
   let code=fs.readFileSync(process.argv[2]||'mobile_app/web_control/app.js','utf8');
   const at=code.lastIndexOf('})();');assert(at>=0);
   code=code.slice(0,at)+'globalThis.__testNav={state};\n'+code.slice(at);
   await cmd('Fetch.fulfillRequest',{requestId:v.params.requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:'text/javascript'}],body:Buffer.from(code).toString('base64')});
  }
 };
 await cmd('Runtime.enable');await cmd('Network.enable');await cmd('Page.enable');await cmd('Emulation.setFocusEmulationEnabled',{enabled:true});
 await cmd('Fetch.enable',{patterns:[{urlPattern:'*/control-assets/app.js*',requestStage:'Request'}]});
 await cmd('Page.addScriptToEvaluateOnNewDocument',{source:`window.__intercepted=[];window.__origFetch=fetch;window.fetch=(path,options={})=>{if((options.method||'GET')!=='GET'){window.__intercepted.push({path,body:JSON.parse(options.body||'{}')});if(String(path).includes('/navigation/activity'))return Promise.resolve(new Response(JSON.stringify({ok:true,grants_motion:false}),{status:200}));return Promise.reject(Error('TEST blocked nonGET'));}return window.__origFetch(path,options);};`});
 await cmd('Page.navigate',{url:'http://127.0.0.1:8765/control'});
 for(let i=0;i<100;i++){if(await evaluate('Boolean(window.__testNav?.state?.status)'))break;await sleep(100);}
 const result=await evaluate(`(()=>{const s=__testNav.state;s.token='TEST_ONLY_BROWSER';s.ws={readyState:1,send:()=>{}};s.status.control.session_authenticated=true;s.status.control.web_authority={owned:true,ready:true,phase:'READY',source:'NAV2'};s.status.control.connection_id='TEST_ONLY_CONNECTION';s.status.control.command_epoch=1;s.status.control.command_mux={available:true,active_source:'NAV2',phase:'SELECTED',graph_errors:[]};s.status.robot_safety={fresh:true,status:{manual_approval:{scope:'NAVIGATION_SUPERVISED',authorized:true}}};s.status.ros_ready=true;window.__time=10000;performance.now=()=>window.__time;document.getElementById('mapMode').value='pan';document.getElementById('mapCanvas').dispatchEvent(new MouseEvent('click',{bubbles:true}));return {syntheticCount:__intercepted.length,focus:document.hasFocus()};})()`);
 assert.equal(result.syntheticCount,0);assert(result.focus);
 const rect=await evaluate(`(()=>{const r=document.getElementById('mapCanvas').getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()`);
 for(let i=0;i<7;i++){
  if(i && process.env.TOTET_REAL_TIME==='1')await sleep(10000);
  await evaluate(`window.__time=${10000+i*10000}`);
  await cmd('Input.dispatchMouseEvent',{type:'mousePressed',...rect,button:'left',buttons:1,clickCount:1});
  await cmd('Input.dispatchMouseEvent',{type:'mouseReleased',...rect,button:'left',buttons:0,clickCount:1});await sleep(50);
 }
 const posts=await evaluate('window.__intercepted');assert.equal(posts.length,7);assert(posts.every(x=>x.path==='/api/v1/navigation/activity'));
 await evaluate('window.__time+=60000');await sleep(250);assert.equal((await evaluate('window.__intercepted.length')),7);
 assert.equal(networkPosts.length,0);assert.equal(errors.length,0,JSON.stringify(errors));
 fs.writeFileSync('logs/nav2_operator_flow_20261024/browser_result.json',JSON.stringify({candidate_in_realChromium:true,real_wall_time_60s:process.env.TOTET_REAL_TIME==='1',trusted_input_over_simulated_60s:7,synthetic_ignored:true,no_input_no_activity:true,production_nonGET:networkPosts,errors},null,2));
 console.log('PASS actualapp Chromium trusted input60s/synthetic ignored/noinput-noactivity; production nonGET0');
 }finally{ws?.close();chrome.kill('SIGTERM');}})().catch(e=>{console.error(e);process.exitCode=1;});
