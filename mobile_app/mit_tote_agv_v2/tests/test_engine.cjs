"use strict";
const assert=require('node:assert/strict');
const E=require('../assets/engine.js'),M=require('../assets/coordinates.js');
let count=0;function test(name,fn){fn();count++;console.log('PASS '+name);}
test('HOST_VALIDATION',()=>{for(const s of ['tote-pi.local','192.168.50.1','localhost'])assert.ok(E.validHost(s));for(const s of ['http://robot','256.1.1.1','a/b','<script>',''])assert.ok(!E.validHost(s));});
test('DEMO_DEFAULT_PAUSED',()=>{const s=new E.Simulator(),p={...s.pose};for(let i=0;i<30;i++)s.update(.1);assert.deepEqual(s.pose,p);});
test('DIFFERENTIAL_FORWARD',()=>{const s=new E.Simulator();s.manual(.1,0);s.update(.1);assert.ok(s.pose.x>-1.5);assert.equal(s.pose.y,-1);assert.ok(s.left>0&&s.right<0);});
test('DIFFERENTIAL_YAW',()=>{const s=new E.Simulator();s.manual(0,.3);s.update(.1);assert.ok(s.pose.yaw_deg>0);});
test('DEADMAN_STOP_SIMULATION',()=>{const s=new E.Simulator();s.manual(.1,0);s.update(.1);s.stop();const p={...s.pose};s.update(.1);assert.deepEqual(s.pose,p);});
test('GOAL_PROGRESS_AND_SUCCESS',()=>{const s=new E.Simulator();s.go({x:-1.3,y:-1,yaw_deg:0});for(let i=0;i<150;i++)s.update(.1);assert.equal(s.nav,'SUCCEEDED');assert.ok(Math.abs(s.pose.x+1.3)<.05);});
test('GOAL_CANCEL',()=>{const s=new E.Simulator();s.go({x:-1,y:-1,yaw_deg:0});s.stop();assert.equal(s.nav,'CANCELED');assert.equal(s.goal,null);});
test('DEMO_OBSTACLE_STOPS',()=>{const s=new E.Simulator();s.pose={available:true,frame:'map',x:.2,y:.6,yaw_deg:0};s.manual(.2,0);s.update(.1);assert.equal(s.nav,'BLOCKED');assert.equal(s.v,0);});
test('DEMO_RESET',()=>{const s=new E.Simulator();s.manual(.1,.3);s.update(.1);s.reset();assert.deepEqual(s.pose,new E.Simulator().pose);});
test('TIMER_NO_TICK_DRIFT',()=>{let now=100;const t=new E.ElapsedTimer(()=>now);t.start();now=3765;assert.equal(t.value(),3665);t.pause();now=8000;assert.equal(t.value(),3665);t.start();now=10000;assert.equal(t.value(),5665);t.reset();assert.equal(t.text(),'00:00:00');});
test('PIXEL_MAP_ROTATED_ORIGIN_ROUNDTRIP',()=>{for(const yaw of [0,.6,-1.5]){const m={width:120,height:105,resolution:.05,origin_x:-3.738,origin_y:-1.984,origin_yaw:yaw};for(const [x,y] of [[0,0],[119,104],[41.5,20.1]]){const p=M.pixelToMap(m,x,y),q=M.mapToPixel(m,p.x,p.y);assert.ok(Math.abs(q.x-x)<1e-9&&Math.abs(q.y-y)<1e-9);}}});
test('Y_INVERSION',()=>{const m={height:80,resolution:.1,origin_x:0,origin_y:0,origin_yaw:0};assert.ok(M.pixelToMap(m,0,0).y>M.pixelToMap(m,0,79).y);});
test('RELATIVE_AND_YAW_WRAP',()=>{assert.equal(M.normalizeYaw(-179-179),2);for(const [a,x,y] of [[0,1,0],[90,0,1],[180,-1,0],[-90,0,-1]]){const p=M.relativeTarget({available:true,frame:'map',x:0,y:0,yaw_deg:a},1,0,0);assert.ok(Math.abs(p.x-x)<1e-8&&Math.abs(p.y-y)<1e-8);}});
console.log(`ENGINE_TESTS=${count} PASS`);
