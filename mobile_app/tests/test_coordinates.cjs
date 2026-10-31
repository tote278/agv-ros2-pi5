"use strict";
const assert = require("node:assert/strict");
const C = require("../web_map/coordinates.js");
for(const angle of [0,17,90,-90,180]) {
  const m={width:640,height:480,resolution:.05,origin_x:-8.4,origin_y:2.1,origin_yaw:angle*Math.PI/180};
  for(const [x,y] of [[-2.3,7.4],[0,0],[6.25,10.1]]) {
    const pixel=C.mapToPixel(m,x,y),map=C.pixelToMap(m,pixel.x,pixel.y);
    assert.ok(Math.hypot(map.x-x,map.y-y)<1e-10);
  }
  for(const [x,y] of [[0,0],[639,479],[20.7,99.2]]) {
    const map=C.pixelToMap(m,x,y),pixel=C.mapToPixel(m,map.x,map.y);
    assert.ok(Math.hypot(pixel.x-x,pixel.y-y)<1e-9);
  }
}
for(const [yaw,x,y] of [[0,1,0],[90,0,1],[180,-1,0],[-90,0,-1]]) {
  const p={available:true,frame:"map",x:0,y:0,yaw_deg:yaw};
  const goal=C.relativeTarget(p,1,0,0);
  assert.ok(Math.hypot(goal.x-x,goal.y-y)<1e-12);
  const back=C.relativeTarget(p,-.5,0,0);
  assert.ok(Math.hypot(back.x+x*.5,back.y+y*.5)<1e-12);
  const steps=C.relativeTarget(p,5*.1,0,0);
  assert.ok(Math.hypot(steps.x-x*.5,steps.y-y*.5)<1e-12);
}
const p={available:true,frame:"map",x:2,y:3,yaw_deg:90};
const lateral=C.relativeTarget(p,.5,.2,90);
assert.ok(Math.abs(lateral.x-1.8)<1e-12 && Math.abs(lateral.y-3.5)<1e-12);
assert.equal(lateral.yaw_deg,180);
assert.equal(C.normalizeYaw(370),10);assert.equal(C.normalizeYaw(-190),170);
assert.throws(()=>C.relativeTarget({...p,frame:"odom"},1,0,0));
assert.throws(()=>C.relativeTarget(p,Infinity,0,0));
console.log("SHARED COORDINATES: PASS (5 origins, round trips, relative/meters/steps/rotation)");
