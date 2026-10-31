/* Production GET/WS only. Never permit command POSTs, even during page close. */
'use strict';
const {chromium}=require('playwright');const assert=require('node:assert/strict');const fs=require('node:fs/promises');
(async()=>{
 const base='http://tote-pi.local:8765',s=await(await fetch(base+'/api/v1/status')).json();
 assert.equal(s.mock,false);assert.ok(s.control.live_locked&&!s.control.commands_enabled);
 const browser=await chromium.launch({headless:true}),context=await browser.newContext({viewport:{width:1440,height:900}});
 const posts=[],errors=[],consoleErrors=[],packets=[],sizes=[],times=[],mapCalls=[];
 await context.route('**/api/v1/**',async r=>{if(r.request().method()!=='GET'){posts.push(r.request().url());return r.abort();}if(r.request().url().includes('/map/'))mapCalls.push(r.request().url());return r.continue();});
 const page=await context.newPage();page.on('pageerror',e=>errors.push(String(e)));page.on('console',m=>{if(m.type()==='error')consoleErrors.push(m.text());});
 page.on('websocket',ws=>ws.on('framereceived',f=>{const p=JSON.parse(f.payload);if(p.type==='telemetry'){packets.push(p);sizes.push(Buffer.byteLength(f.payload));times.push(Date.now());}}));
 try{
  assert.equal((await page.goto(base+'/control')).status(),200);
  await page.waitForFunction(()=>document.getElementById('connection').textContent==='CONNECTED');
  await page.waitForTimeout(1000);
  await page.locator('[data-tab=diagnostics]').click();
  const cdp=await context.newCDPSession(page);await cdp.send('Performance.enable');const before=(await cdp.send('Performance.getMetrics')).metrics;
  await page.waitForTimeout(10000);const after=(await cdp.send('Performance.getMetrics')).metrics;
  assert.ok(packets.length>=80);assert.ok(packets.every(p=>!p.status.mock&&p.status.control.live_locked&&!p.status.control.commands_enabled));
  assert.ok((await page.locator('#commandLock').textContent()).includes('KHÓA'));
  assert.equal(await page.locator('#demoBanner').isVisible(),false);
  assert.equal(await page.locator('[data-drive]:not([disabled])').count(),0);
  assert.equal(mapCalls.length,0,'No map must not produce 404 polling');
  assert.ok(packets.every(p=>p.map_revision===null&&!p.status.selected_map.valid));
  assert.ok(packets.every(p=>Object.values(p.visual).every(v=>!v.points.length)));
  const get=(m,k)=>m.find(v=>v.name===k)?.value;
  const result={PRODUCTION_HTTP:200,LIVE_WS:'PASS',LIVE_FAKE_DATA:'NONE',COMMAND_LOCK:'LOCKED',api_posts:posts,browser_errors:errors,
   native_console_errors:consoleErrors,map_requests:mapCalls,
   ws_update_hz:(times.length-1)/((times.at(-1)-times[0])/1000),
   ws_payload_bytes:{mean:sizes.reduce((a,b)=>a+b,0)/sizes.length,max:Math.max(...sizes),min:Math.min(...sizes)},
   browser_main_thread_cpu_percent:100*(get(after,'TaskDuration')-get(before,'TaskDuration'))/(get(after,'Timestamp')-get(before,'Timestamp')),
   browser_heap_mb:{before:get(before,'JSHeapUsedSize')/1024/1024,after:get(after,'JSHeapUsedSize')/1024/1024},
   telemetry_age:await page.locator('#telemetryAge').textContent(),last_health:packets.at(-1).status.health,
   hardware_observation:'Encoder/pose drift outside web scope: unchanged, not masked, not fixed'};
  assert.deepEqual(posts,[]);assert.deepEqual(errors,[]);
  assert.ok(consoleErrors.length<=1,'Unexpected console error loop');
  await fs.writeFile('/tmp/tote-web-hardening/production_result.json',JSON.stringify(result,null,2));
  await page.screenshot({path:'/tmp/tote-web-hardening/production-web.png',fullPage:true});console.log(JSON.stringify(result,null,2));
 }finally{await context.close();await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});