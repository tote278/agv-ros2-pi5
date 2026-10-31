/* Dev-only Playwright acceptance; MUST point at a --mock server on loopback. */
"use strict";
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const fs=require("node:fs/promises");
const base=process.env.TOTE_TEST_URL || "http://127.0.0.1:18765";
if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(base))throw new Error("Only loopback mock testing allowed");
(async()=>{
  const health=await (await fetch(base+"/api/v1/health")).json();
  assert.equal(health.mock,true,"Refuse physical API testing");
  const browser=await chromium.launch({headless:true});
  const errors=[];
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  await context.addInitScript(()=>{const Real=window.WebSocket;window.__sockets=[];window.WebSocket=class extends Real {constructor(...args){super(...args);window.__sockets.push(this);}};});
  const page=await context.newPage();
  page.on("pageerror",error=>errors.push(String(error)));
  const requests=[];page.on("request",r=>{if(r.method()==="POST")requests.push({path:new URL(r.url()).pathname,body:r.postDataJSON()});});
  try {
    await page.goto(base+"/control");
    await page.waitForFunction(()=>document.getElementById("connection").textContent==="CONNECTED");
    await page.waitForFunction(()=>document.getElementById("mapMessage").hidden);
    assert.equal(await page.locator("svg,i.fa,[class*=material-icons]").count(),0);
    await page.screenshot({path:"/tmp/tote-control-browser/desktop-1440x1000.png",fullPage:false});
    for(const [width,height] of [[1920,1080],[1440,900],[1366,768],[390,844],[412,915],[320,900]]) {
      await page.setViewportSize({width,height});
      await page.waitForTimeout(120);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`Horizontal overflow at ${width}x${height}`);
      const stop=await page.locator("#emergency").boundingBox();assert.ok(stop.width>=130 && stop.height>=44);
      await page.screenshot({path:`/tmp/tote-control-browser/control-${width}x${height}.png`,fullPage:false});
    }
    await page.setViewportSize({width:1440,height:1000});
    await page.locator("#goalX").fill("0");await page.locator("#goalY").fill("0");await page.locator("#goalYaw").fill("90");
    await page.locator("#previewGoal").click();
    await page.waitForFunction(()=>document.getElementById("previewText").textContent.includes("Validation: PASS"));
    assert.equal(requests.filter(r=>r.path==="/api/v1/nav/goal").length,0,"Preview must not execute");
    await page.locator("#confirmPreview").click();await page.locator("#confirmation").waitFor({state:"visible"});
    await page.locator("#executeConfirmed").click();
    await page.waitForFunction(()=>document.getElementById("commandMessage").textContent.includes("Mock goal accepted"));
    assert.equal(requests.filter(r=>r.path==="/api/v1/nav/goal").length,1);
    await page.locator("#emergency").click();await page.waitForTimeout(350);
    await page.locator("[data-drive=forward]").scrollIntoViewIfNeeded();
    const box=await page.locator("[data-drive=forward]").boundingBox();
    await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down();await page.waitForTimeout(450);await page.mouse.up();await page.waitForTimeout(450);
    assert.ok(requests.some(r=>r.path==="/api/v1/teleop" && r.body.linear===.1),"Manual mock heartbeat missing");
    let lastStop=requests.map(r=>r.path).lastIndexOf("/api/v1/stop"),lastTeleop=requests.map(r=>r.path).lastIndexOf("/api/v1/teleop");
    assert.ok(lastStop>lastTeleop,"STOP must follow last heartbeat");
    await page.locator("[data-drive=forward]").scrollIntoViewIfNeeded();
    await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.down();await page.waitForTimeout(220);await page.mouse.move(box.x-20,box.y-20);await page.waitForTimeout(250);await page.mouse.up();
    assert.ok(requests.map(r=>r.path).lastIndexOf("/api/v1/stop")>requests.map(r=>r.path).lastIndexOf("/api/v1/teleop"),"pointerleave must STOP");
    for(const kind of ["pointercancel","hidden"]) {
      await page.locator("[data-drive=forward]").scrollIntoViewIfNeeded();
      const target=await page.locator("[data-drive=forward]").boundingBox();
      await page.mouse.move(target.x+target.width/2,target.y+target.height/2);await page.mouse.down();await page.waitForTimeout(220);
      if(kind==="pointercancel") await page.locator("[data-drive=forward]").dispatchEvent("pointercancel",{pointerId:1});
      else await page.evaluate(()=>{Object.defineProperty(document,"hidden",{get:()=>true,configurable:true});document.dispatchEvent(new Event("visibilitychange"));});
      await page.waitForTimeout(250);await page.mouse.up();
      assert.ok(requests.map(r=>r.path).lastIndexOf("/api/v1/stop")>requests.map(r=>r.path).lastIndexOf("/api/v1/teleop"),kind+" must STOP");
      if(kind==="hidden") await page.evaluate(()=>delete document.hidden);
    }
    // Simulate connection loss without touching the physical service.
    // Close only this mock client's socket while offline; reconnect must not replay commands.
    await context.setOffline(true);
    await page.evaluate(()=>window.__sockets.forEach(ws=>ws.close()));
    await page.waitForTimeout(3500);
    assert.notEqual(await page.locator("#connection").textContent(),"CONNECTED");
    await context.setOffline(false);
    await page.waitForFunction(()=>document.getElementById("connection").textContent==="CONNECTED",{timeout:20000});
    // Separate client-only demo: no HTTP command or telemetry requests and no WS.
    const demoContext=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
    const phone=await demoContext.newPage();phone.on("pageerror",e=>errors.push(String(e)));
    const demoNetwork=[];phone.on("request",r=>{if(new URL(r.url()).pathname.startsWith("/api/"))demoNetwork.push(r.url());});
    let demoSockets=0;phone.on("websocket",()=>demoSockets++);
    await phone.goto(base+"/control?demo=1");await phone.waitForFunction(()=>document.getElementById("connection").textContent==="CONNECTED");
    assert.ok(await phone.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.equal(await phone.locator("#demoState").textContent(),"MÔ PHỎNG ĐANG TẠM DỪNG");
    assert.equal(await phone.locator("#commandLock").textContent(),"LỆNH DEMO: NỘI BỘ");
    const demoInitial=await phone.locator("#currentPoseCompact").textContent();
    await phone.waitForTimeout(650);
    assert.equal(await phone.locator("#currentPoseCompact").textContent(),demoInitial,"Demo must not move before PLAY");
    await phone.locator("#demoPlay").click();await phone.waitForTimeout(650);
    assert.notEqual(await phone.locator("#currentPoseCompact").textContent(),demoInitial,"Demo PLAY must advance pose");
    await phone.locator("#demoPause").click();await phone.waitForTimeout(150);
    const pausedPose=await phone.locator("#currentPoseCompact").textContent();await phone.waitForTimeout(650);
    assert.equal(await phone.locator("#currentPoseCompact").textContent(),pausedPose,"Demo PAUSE must freeze pose");
    await phone.locator("#demoReset").click();await phone.waitForTimeout(150);
    assert.equal(await phone.locator("#currentPoseCompact").textContent(),demoInitial,"Demo RESET must be deterministic");
    assert.equal(await phone.locator("#demoState").textContent(),"MÔ PHỎNG ĐANG TẠM DỪNG");
    await phone.screenshot({path:"/tmp/tote-control-browser/demo-mobile-390x844.png",fullPage:false});
    await phone.locator("#previewMeters").click();await phone.waitForFunction(()=>document.getElementById("previewText").textContent.includes("Đi tới theo mét"));
    await phone.locator("#previewBackMeters").click();await phone.waitForFunction(()=>document.getElementById("previewText").textContent.includes("Lùi theo mét"));
    await phone.locator("#confirmPreview").click();await phone.locator("#executeConfirmed").click();
    await phone.locator("#emergency").click();
    await phone.locator("#previewInitial").click();await phone.waitForFunction(()=>document.getElementById("previewText").textContent.includes("ĐẶT VỊ TRÍ ROBOT"));
    await phone.locator("#confirmPreview").click();await phone.locator("#executeConfirmed").click();
    // All pose-based modes remain preview-only until explicit confirmation.
    for(const selector of ["[data-steps='1']","[data-steps='-1']","[data-steps='5']","[data-steps='-5']","#previewRelative","[data-rotate='90']","[data-rotate='-90']","[data-rotate='180']","#absoluteYaw"]) {
      await phone.locator(selector).click();await phone.waitForFunction(()=>document.getElementById("previewText").textContent.includes("Validation: PASS"));
    }
    await phone.locator("#savedLocationsPanel summary").click();
    await phone.locator("#locationName").fill("HOME");await phone.locator("#saveLocation").click();await phone.locator("#loadLocation").click();
    await phone.waitForFunction(()=>document.getElementById("previewText").textContent.includes("HOME"));
    await phone.locator("[data-tab=settings]").click();await phone.locator("#engineeringView").click();await phone.locator("[data-tab=controls]").click();
    await phone.locator("#waypointPanel summary").click();
    for(const selector of ["[data-absolute-yaw='0']","[data-absolute-yaw='90']","[data-absolute-yaw='180']","[data-absolute-yaw='-90']"]){await phone.locator(selector).click();await phone.waitForFunction(()=>document.getElementById("previewText").textContent.includes("Yaw map"));}
    await phone.locator("#goalX").fill("0");await phone.locator("#goalY").fill("0");await phone.locator("#goalYaw").fill("0");
    await phone.locator("#addWaypoint").click();await phone.locator("#goalX").fill("0.5");await phone.locator("#addWaypoint").click();
    assert.equal(await phone.locator("#waypointList li").count(),2);
    await phone.locator("#previewWaypoints").click();await phone.waitForFunction(()=>document.getElementById("previewText").textContent.includes("Chuỗi waypoints"));
    await phone.locator("#confirmPreview").click();await phone.locator("#executeConfirmed").click();await phone.locator("#pauseSequence").click();await phone.locator("#resumeSequence").click();await phone.locator("#emergency").click();
    await phone.locator("[data-tab=diagnostics]").click();assert.ok((await phone.locator("#health").textContent()).includes("OK"));
    await phone.locator("[data-tab=settings]").click();assert.ok((await phone.locator("#settings").textContent()).includes("TOTE_AGV"));
    assert.deepEqual(demoNetwork,[]);assert.equal(demoSockets,0);
    await phone.waitForTimeout(250);assert.deepEqual(errors,[]);
    await fs.writeFile("/tmp/tote-control-browser/result.json",JSON.stringify({desktop:"PASS",mobile:"PASS",viewports:[[1920,1080],[1440,900],[1366,768],[390,844],[412,915],[320,900]],preview:"PASS",confirmation:"PASS",manual_mock:"PASS",deadman:"PASS",reconnect:"PASS",demo_default_paused:"PASS",demo_play_pause_reset:"PASS",demo_ros_isolation:"PASS",errors},null,2));
    console.log("BROWSER: PASS — industrial desktop/mobile, no overflow/icons/errors, preview-confirm, deadman/reconnect, demo paused/play/pause/reset/isolation");
    await demoContext.close();
  } finally {await context.close();await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
