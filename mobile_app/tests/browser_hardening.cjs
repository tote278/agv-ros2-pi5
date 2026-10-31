/* Web-only; starts its own loopback fixture with NO ROS runtime. */
'use strict';
const {chromium}=require('playwright');
const {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises');
const path=require('node:path');
const root=path.resolve(__dirname,'../..'),base='http://127.0.0.1:18766',ui='http://localhost:18766';
let server;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function start(variant=0,legacy=false){
 server=spawn(path.join(root,'mobile_app/.venv/bin/python'),[path.join(__dirname,'live_web_fixture.py')],{cwd:root,env:{...process.env,TOTE_FIXTURE_MAP_VARIANT:String(variant),TOTE_FIXTURE_LEGACY_INITIAL:legacy?'1':'0'},stdio:['ignore','pipe','pipe']});
 let log='';server.stdout.on('data',v=>log+=v);server.stderr.on('data',v=>log+=v);
 server.on('exit',()=>fs.writeFile('/tmp/tote-web-hardening/fixture-'+variant+'.log',log));
 for(let i=0;i<80;i++){try{const r=await fetch(base+'/__fixture/info');const info=await r.json();assert.equal(info.fixture,'TOTE_WEB_NO_ROS');assert.equal(info.no_ros_runtime,true);return;}catch(e){if(server.exitCode!==null)throw new Error(log);await sleep(100);}}
 throw new Error('Fixture failed to start');
}
async function stop(){if(!server||server.exitCode!==null)return;const exited=new Promise(r=>server.once('exit',r));server.kill('SIGTERM');await Promise.race([exited,sleep(5000)]);if(server.exitCode===null){server.kill('SIGKILL');await exited;}}
async function state(body){const r=await fetch(base+'/__fixture/state',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});assert.ok(r.ok);}
(async()=>{
 await start();const browser=await chromium.launch({headless:true});const context=await browser.newContext({viewport:{width:1440,height:900}});
 const errors=[],posts=[],results={},frames=[];let mapRequests=0;
 await context.route('**/api/v1/**',async r=>{if(r.request().method()!=='GET'){posts.push(r.request().url());return r.abort();}if(r.request().url().includes('/map/'))mapRequests++;return r.continue();});
 await context.addInitScript(()=>{const W=window.WebSocket;window.__sockets=[];window.WebSocket=class extends W{constructor(...a){super(...a);window.__sockets.push(this);}};});
 const page=await context.newPage();page.on('pageerror',e=>errors.push(String(e)));
 page.on('websocket',ws=>ws.on('framereceived',f=>{try{const p=JSON.parse(f.payload);if(p.type==='telemetry')frames.push(p);}catch(_){}}));
 const wait=async(fn)=>page.waitForFunction(fn,null,{timeout:15000});
 const health=async()=>page.locator('#health').evaluate(e=>Object.fromEntries([...e.children].map(v=>[v.children[0].textContent,v.children[1].textContent])));
 const off=async()=>{await wait(()=>{const text=document.getElementById('health').textContent;return text.includes('odometryOFF')&&text.includes('imuOFF')&&text.includes('ekfOFF')&&text.includes('esp32OFF')&&text.includes('lidarOFF');});};
 const on=async()=>wait(()=>{const t=document.getElementById('health').textContent;return t.includes('odometryOK')&&t.includes('imuOK')&&t.includes('ekfOK')&&t.includes('lidarOK')&&t.includes('esp32OK');});
 try{
  assert.equal((await page.goto(ui+'/control')).status(),200);
  await wait(()=>document.getElementById('connection').textContent==='CONNECTED');await off();
  assert.ok((await page.locator('#statusStrip').textContent()).includes('NOT SELECTED'));
  assert.ok((await page.locator('#statusStrip').textContent()).includes('WAITING'));
  assert.equal(mapRequests,0,'No map must not generate repeated 404 requests');results.LIVE_TOPIC_OFF='PASS';results.NO_FAKE_MAP='PASS';results.NO_FAKE_POSE='PASS';
  await state({on:true});await on();results.LIVE_TOPIC_ON='PASS';
  await state({on:false});await off();await state({on:true});await on();results.LIVE_TOPIC_RECOVERY='PASS';
  await state({stale_odom:true});await wait(()=>document.getElementById('health').textContent.includes('odometryOFF'));results.STALE_ODOM='PASS';
  await state({stale_odom:false,stale_scan:true});await wait(()=>document.getElementById('health').textContent.includes('lidarOFF'));results.STALE_SCAN='PASS';
  await state({stale_scan:false,map:true,nav:true});await on();await wait(()=>document.getElementById('mapSource').textContent.includes('30×20'));
  await wait(()=>[...document.getElementById('statusStrip').children].some(v=>v.textContent==='NAV2: READY'));
  const epoch=frames.at(-1).backend_id;
  await state({stale_pose:true});await wait(()=>document.getElementById('currentPoseCompact').textContent==='KHÔNG CÓ POSE ROBOT');results.STALE_POSE='PASS';
  await state({stale_pose:false});await wait(()=>document.getElementById('currentPoseCompact').textContent.includes('HIỆN TẠI'));
  await state({silent:true});await wait(()=>document.getElementById('connection').textContent==='DEGRADED');
  await wait(()=>document.getElementById('connection').textContent==='DISCONNECTED');await off();
  assert.equal(await page.locator('#currentPoseCompact').textContent(),'KHÔNG CÓ POSE ROBOT');
  await state({silent:false});await wait(()=>document.getElementById('connection').textContent==='CONNECTED');await on();
  results.STALLED_WS_AGE='PASS';results.STALE_HUD_ON_DISCONNECT='PASS';
  await context.setOffline(true);await page.evaluate(()=>window.__sockets.forEach(ws=>ws.close()));
  await wait(()=>document.getElementById('connection').textContent==='DISCONNECTED');await off();
  await context.setOffline(false);await wait(()=>document.getElementById('connection').textContent==='CONNECTED');await on();results.WS_RECONNECT='PASS';
  // Entire backend process restart: map revision becomes 1 again but geometry changes.
  await stop();await wait(()=>document.getElementById('connection').textContent==='DISCONNECTED');await off();
  await start(1);await state({on:true,map:true,nav:true});
  await wait(()=>document.getElementById('connection').textContent==='CONNECTED');await on();
  await wait(()=>document.getElementById('mapSource').textContent.includes('40×20'));
  assert.notEqual(frames.at(-1).backend_id,epoch);results.BACKEND_RESTART='PASS';results.MAP_EPOCH_RECOVERY='PASS';
  await state({map:false,nav:false});await wait(()=>document.getElementById('mapSource').textContent==='CHƯA CÓ BẢN ĐỒ');
  await wait(()=>[...document.getElementById('statusStrip').children].some(v=>v.textContent==='NAV2: NOT READY'));
  const calls=mapRequests;await sleep(1500);assert.equal(mapRequests,calls);results.MAP_UNLOAD='PASS';
  await state({map:true,nav:true});await wait(()=>document.getElementById('mapSource').textContent.includes('40×20'));results.MAP_LIVE_PIPELINE='PASS';results.NAV2_LIVE_PIPELINE='PASS';
  // Host localhost uses real-live acceptance rules, unlike the explicit 127 mock dev server.
  await state({silent:true});const fake=structuredClone(frames.at(-1));fake.status.mock=true;fake.status.pose={available:true,frame:'map',x:.6,y:0,yaw_deg:25,timestamp:Date.now()/1000};
  await page.evaluate(p=>window.__sockets.at(-1).dispatchEvent(new MessageEvent('message',{data:JSON.stringify(p)})),fake);
  assert.equal(await page.locator('#currentPoseCompact').textContent(),'KHÔNG CÓ POSE ROBOT');
  assert.equal(await page.locator('#mapSource').textContent(),'CHƯA CÓ BẢN ĐỒ');results.LIVE_NO_DEMO_DATA='PASS';
  await state({silent:false});await wait(()=>document.getElementById('connection').textContent==='CONNECTED');await on();
  // Bad points/malformed frames cannot crash the canvas or create an exception loop.
  await state({silent:true});const bad=structuredClone(frames.at(-1));bad.visual={scan:{frame:'map',points:[null,['bad',null],[null,1]],timestamp:0,age_sec:0}};
  await page.evaluate(p=>{const ws=window.__sockets.at(-1);ws.dispatchEvent(new MessageEvent('message',{data:JSON.stringify(p)}));ws.dispatchEvent(new MessageEvent('message',{data:JSON.stringify({type:'telemetry',status:{}})}));for(let i=0;i<20;i++)ws.dispatchEvent(new MessageEvent('message',{data:'invalid json'}));},bad);
  await sleep(1100);assert.ok((await page.locator('#statusStrip').textContent()).includes('CHẾ ĐỘ: NAVIGATION'));
  await state({silent:false});await wait(()=>document.getElementById('connection').textContent==='CONNECTED');
  assert.deepEqual(errors,[]);assert.deepEqual(posts,[]);results.NO_BROWSER_ERROR_LOOP='PASS';results.MALFORMED_FRAME_IGNORED='PASS';
  const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');const m0=(await cdp.send('Performance.getMetrics')).metrics;
  await sleep(2000);const m1=(await cdp.send('Performance.getMetrics')).metrics;
  const get=(m,k)=>m.find(v=>v.name===k)?.value;
  results.browser_main_thread_cpu_percent=100*(get(m1,'TaskDuration')-get(m0,'TaskDuration'))/(get(m1,'Timestamp')-get(m0,'Timestamp'));
  results.browser_heap_mb=get(m1,'JSHeapUsedSize')/1024/1024;
  const demo=await browser.newContext({viewport:{width:390,height:844}}),phone=await demo.newPage();const network=[];let sockets=0;
  phone.on('request',r=>{if(r.url().includes('/api/'))network.push(r.url());});phone.on('websocket',()=>sockets++);phone.on('pageerror',e=>errors.push(String(e)));
  await phone.goto(ui+'/control?demo=1');await phone.waitForFunction(()=>document.getElementById('connection').textContent==='CONNECTED');const pose0=await phone.locator('#currentPoseCompact').textContent();await sleep(500);assert.equal(await phone.locator('#currentPoseCompact').textContent(),pose0);
  await phone.locator('#demoPlay').click();await sleep(400);await phone.locator('#demoPause').click();await phone.locator('#emergency').click();
  assert.deepEqual(network,[]);assert.equal(sockets,0);results.DEMO_NO_REAL_POST='PASS';results.DEMO_ISOLATION='PASS';await demo.close();
  assert.deepEqual(errors,[]);results.errors=errors;results.api_command_posts=posts;
  await page.screenshot({path:'/tmp/tote-web-hardening/hardened-live-fixture.png',fullPage:true});
  await context.close();
  // Compatibility: old status/WS/meta without epoch fields, same revision after restart.
  await state({legacy:true});const legacy=await browser.newContext(),oldClient=await legacy.newPage();
  oldClient.on('pageerror',e=>errors.push(String(e)));
  await legacy.route('**/api/v1/**',async r=>{if(r.request().method()!=='GET'){posts.push(r.request().url());return r.abort();}
    if(r.request().url().includes('/map/meta')){const response=await r.fetch(),meta=await response.json();delete meta.backend_id;return r.fulfill({response,json:meta});}return r.continue();});
  await oldClient.goto(ui+'/control');await oldClient.waitForFunction(()=>document.getElementById('mapSource').textContent.includes('40×20'));
  await stop();await oldClient.waitForFunction(()=>document.getElementById('connection').textContent==='DISCONNECTED');
  await start(2,true);
  await oldClient.waitForFunction(()=>document.getElementById('mapSource').textContent.includes('50×20'),null,{timeout:15000});
  results.LEGACY_NO_EPOCH_RESTART='PASS';assert.deepEqual(errors,[]);assert.deepEqual(posts,[]);await legacy.close();
  await fs.writeFile('/tmp/tote-web-hardening/browser_result.json',JSON.stringify(results,null,2));console.log(JSON.stringify(results,null,2));
 }finally{await context.close();await browser.close();await stop();}
})().catch(async e=>{console.error(e);await stop();process.exitCode=1;});