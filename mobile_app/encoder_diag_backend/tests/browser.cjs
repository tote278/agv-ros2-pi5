'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const live = process.argv.includes('--live');
const base = live ? 'http://tote-pi.local:8770' : 'http://127.0.0.1:18770';
const output = process.env.DIAG_TEST_OUTPUT || '/tmp/tote-encoder-diag-browser';
(async () => {
  await fs.mkdir(output, {recursive:true});
  const browser = await chromium.launch({headless:true});
  const results = [];
  try {
    for (const mobile of [false,true]) {
      const context = await browser.newContext({viewport: mobile ? {width:390,height:844} : {width:1440,height:1000}, isMobile:mobile, hasTouch:mobile});
      const page = await context.newPage(), errors=[], packets=[], sent=[], times=[];
      page.on('pageerror', error => errors.push(String(error)));
      page.on('console', message => { if(message.type()==='error') errors.push(message.text()); });
      page.on('websocket', socket => {
        socket.on('framereceived', frame => { const p=JSON.parse(frame.payload); if(p.type==='telemetry'){packets.push(p);times.push(Date.now());} });
        socket.on('framesent', frame => sent.push(JSON.parse(frame.payload)));
      });
      assert.equal((await page.goto(base)).status(),200);
      await page.waitForFunction(() => document.getElementById('connection').textContent==='WS CONNECTED');
      await page.waitForFunction(() => document.getElementById('leftRaw').textContent!=='—');
      assert.equal(await page.locator('#deadman').isDisabled(),true);
      assert.equal(await page.locator('#bench').isChecked(),false);
      assert.equal(await page.locator('#confirm').isChecked(),false);
      assert.equal(await page.locator('#motorLock').textContent(),'MOTOR LOCKED');
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth),true);
      await page.waitForTimeout(1000);
      assert.ok(packets.length >= 10);
      if (live) {
        assert.ok(packets.every(p => !p.safety.bench && !p.safety.deadman && p.nonzero_count===0 && p.publish_count===0 && !p.ros.publisher));
        assert.ok(sent.every(p => p.action==='heartbeat'), 'Production browser must be telemetry-only');
      } else {
        const start = (await (await fetch(base+'/api/state')).json()).nonzero_count;
        await page.locator('#bench').check();
        assert.equal(await page.locator('#deadman').isDisabled(),true);
        await page.locator('#confirm').check();
        await page.waitForFunction(() => !document.getElementById('deadman').disabled);
        await page.locator('[data-linear="0.08"]').click();
        await page.locator('#deadman').scrollIntoViewIfNeeded();
        const box = await page.locator('#deadman').boundingBox();
        const cdp = mobile ? await context.newCDPSession(page) : null;
        const down = async () => {
          if(mobile) await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:box.x+box.width/2,y:box.y+box.height/2}]});
          else { await page.mouse.move(box.x+box.width/2,box.y+box.height/2); await page.mouse.down(); }
        };
        const up = async () => {
          if(mobile) await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
          else await page.mouse.up();
        };
        await down();
        await page.waitForFunction(() => document.getElementById('runTime').textContent!=='0.00');
        await page.waitForTimeout(500); await up();
        await page.waitForFunction(() => document.getElementById('postStatus').textContent.includes('RUNNING'));
        let status = await (await fetch(base+'/api/state')).json();
        assert.equal(status.safety.deadman,false); assert.equal(status.command.linear_x,0);
        assert.ok(status.nonzero_count > start);
        await down(); await page.waitForTimeout(5300); await up();
        status = await (await fetch(base+'/api/state')).json();
        assert.equal(status.safety.deadman,false); assert.equal(status.command.linear_x,0);
        assert.ok(status.run_time<=5);
        assert.ok(status.post_stop);
        await page.locator('#bench').uncheck();
        await page.waitForFunction(() => document.getElementById('motorLock').textContent==='MOTOR LOCKED');
        assert.equal(await page.locator('#deadman').isDisabled(),true);
        // Reconnection must leave confirmation and bench unchecked.
        await page.evaluate(() => window.dispatchEvent(new PageTransitionEvent('pagehide')));
        await page.waitForTimeout(1900);
        assert.equal(await page.locator('#bench').isChecked(),false);
        assert.equal(await page.locator('#confirm').isChecked(),false);
      }
      await page.screenshot({path:`${output}/${live?'live':'mock'}-${mobile?'mobile':'desktop'}.png`,fullPage:true});
      assert.deepEqual(errors,[]);
      results.push({viewport:mobile?'mobile':'desktop',HTTP:200,WS:'PASS',console_errors:errors,packets:packets.length,hz:(times.length-1)/((times.at(-1)-times[0])/1000),real_motor_commands:'NONE'});
      await context.close();
    }
    await fs.writeFile(`${output}/${live?'live':'mock'}-browser.json`,JSON.stringify(results,null,2));
    console.log(JSON.stringify(results,null,2));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode=1; });
