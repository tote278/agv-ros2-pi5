/* Production UI read-only smoke: ALL API POSTs are intercepted and aborted. */
"use strict";
const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const os=require("node:os");
const fs=require("node:fs/promises");
(async()=>{
  const base="http://127.0.0.1:8765";
  const response=await fetch(base+"/api/v1/status"),status=await response.json();
  assert.equal(response.status,200);
  assert.equal(status.mock,false);assert.equal(status.control.live_locked,true);
  assert.equal(status.control.commands_enabled,false);
  assert.equal(status.pose.available,false);assert.equal(status.pose.x,null);
  assert.equal(status.map_state,"NOT SELECTED");
  assert.equal(status.localization_display,"WAITING");
  assert.equal(status.navigation_display,"NOT READY");
  const map=await fetch(base+"/api/v1/map/meta");assert.equal(map.status,404);
  for(const key of ["esp32","lidar","imu","odometry","ekf","map","amcl","nav2","safety"]) assert.equal(status.health[key],"OFF");
  assert.ok(status.battery.available && status.battery.detail.includes("INA219"));
  assert.ok(Number.isFinite(status.battery.voltage) && status.battery.voltage>9);
  assert.ok(Number.isFinite(status.battery.percent) && Number.isFinite(status.battery.current) && Number.isFinite(status.battery.power));
  assert.ok(status.battery.age_sec<3);
  const actualIPs=os.networkInterfaces().wlan0.filter(v=>v.family==="IPv4").map(v=>v.address);
  assert.deepEqual(status.system.network_ips.wlan0,actualIPs);
  const browser=await chromium.launch({headless:true});
  const context=await browser.newContext({viewport:{width:1280,height:900}});
  const blocked=[];
  await context.route("**/api/**",route=>{
    if(route.request().method()!=="GET"){blocked.push(route.request().url());return route.abort();}
    return route.continue();
  });
  const page=await context.newPage(),errors=[],packets=[];page.on("pageerror",error=>errors.push(String(error)));
  page.on("websocket",ws=>ws.on("framereceived",frame=>{try{packets.push(JSON.parse(frame.payload));}catch(_) {}}));
  try{
    await page.goto(base+"/control");
    await page.waitForFunction(()=>document.getElementById("connection").textContent==="CONNECTED");
    const banner=await page.locator("#safetyBanner").textContent();
    assert.ok(banner.includes("KHÔNG CÓ DỮ LIỆU ROBOT")||banner.includes("CHỈ QUAN SÁT"));
    assert.equal(await page.locator("#commandLock").textContent(),"LỆNH ROBOT THẬT: KHÓA");
    const pose=await page.locator("#currentPoseCompact").textContent();
    assert.ok(pose.includes("KHÔNG CÓ POSE ROBOT")||status.pose.available,"Live UI must not create a fake pose");
    assert.notEqual(status.localization_state,"LOCALIZED");
    assert.equal(status.navigation_ready,false);
    for(const button of await page.locator("[data-drive]").all())assert.equal(await button.isDisabled(),true);
    assert.equal(await page.locator("#demoBanner").isVisible(),false);
    assert.ok(await page.evaluate(()=>["demoPlay","demoPause","demoReset"].every(id=>document.getElementById(id).onclick===null)));
    assert.ok((await page.locator("#statusStrip").textContent()).includes("NOT SELECTED"));
    assert.ok((await page.locator("#statusStrip").textContent()).includes("WAITING"));
    assert.ok((await page.locator("#statusStrip").textContent()).includes("NOT READY"));
    await page.locator("[data-tab=diagnostics]").click();
    assert.ok((await page.locator("#health").textContent()).includes("OFF"));
    for(const id of ["tfMapOdom","tfOdomBase","tfBaseLaser"]) assert.equal(await page.locator("#"+id).textContent(),"UNAVAILABLE");
    await page.locator("[data-tab=status]").click();
    assert.ok((await page.locator("#batteryStatus").textContent()).includes("INA219"));
    await page.locator("#checkReadiness").click();
    await page.waitForFunction(()=>document.getElementById("readiness").textContent.includes("NOT READY"));
    await page.waitForTimeout(1100);
    const telemetry=packets.filter(p=>p.type==="telemetry");
    assert.ok(telemetry.length>=8,"Expected real telemetry near 10 Hz");
    assert.ok(packets.some(p=>p.type==="pong"),"Real WS latency handshake missing");
    assert.ok(telemetry.every(p=>!p.status.mock && !p.status.pose.available && p.map_revision===null));
    assert.ok(telemetry.every(p=>Object.values(p.visual).every(layer=>!layer.points.length)));
    assert.ok(telemetry.every(p=>p.status.control.live_locked));
    assert.deepEqual(blocked,[]);assert.deepEqual(errors,[]);
    await fs.writeFile("/tmp/tote-control-browser/live-v2-result.json",JSON.stringify({
      LIVE_HTTP:"PASS",LIVE_NO_DEMO_POSE:"PASS",LIVE_NO_DEMO_MAP:"PASS",LIVE_UNAVAILABLE_SENSOR:"PASS",
      LIVE_REAL_BATTERY:"PASS",LIVE_NETWORK:"PASS",LIVE_WS:"PASS",REAL_COMMAND_LOCK:"LOCKED",
      TELEMETRY_PACKETS:telemetry.length,POSTS_BLOCKED:blocked,ERRORS:errors},null,2));
    await page.screenshot({path:"/tmp/tote-control-browser/production-readonly.png",fullPage:false});
    console.log("PRODUCTION READ-ONLY: PASS — live lock, no fake pose/readiness, WS, INA219, negative readiness; no command POSTs");
  }finally{await context.close();await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
