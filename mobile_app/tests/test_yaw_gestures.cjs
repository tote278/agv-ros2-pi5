"use strict";
const assert=require('node:assert/strict'), C=require('../web_map/coordinates.js');
let cases=0;
for(const yaw of [0,5,-5,45,-45,90,-90,180,-180,5.037492]) {
  const a=yaw*Math.PI/180,start={x:.524,y:-.313},end={x:start.x+.4*Math.cos(a),y:start.y+.4*Math.sin(a)};
  for(const origin of [0,.47,-1.9]) for(const scale of [.7,5,17]) for(const pan of [-90,130]) {
    const m={width:104,height:105,resolution:.05,origin_x:-1.457,origin_y:-3.192,origin_yaw:origin},v={scale,ox:pan,oy:73};
    const s=C.mapToScreen(m,v,start.x,start.y),e=C.mapToScreen(m,v,end.x,end.y);
    const p=C.screenToMap(m,v,s.x,s.y),q=C.screenToMap(m,v,e.x,e.y);
    const actual=C.headingFromMapPoints(p,q,0);
    assert.ok(Math.abs(C.normalizeYaw(actual-yaw))<1e-9,`${yaw}: ${actual}`);
    const quat={z:Math.sin(actual*Math.PI/360),w:Math.cos(actual*Math.PI/360)};
    assert.ok(Math.abs(C.normalizeYaw(2*Math.atan2(quat.z,quat.w)*180/Math.PI-yaw))<1e-9);
    cases++;
  }
}
for(const dpr of [1,1.25,1.5,2,3]) {
  const m=C.canvasMetrics(389.37,411.19,dpr);
  assert.ok(Math.abs(m.width/m.scaleX-389.37)<1e-9);
  assert.ok(Math.abs(m.height/m.scaleY-411.19)<1e-9);
}
assert.equal(C.canvasMetrics(0,300,2),null);
assert.equal(C.headingFromMapPoints({x:0,y:0},{x:0,y:0},37),37);
console.log(`PASS ${cases} yaw/zoom/pan/origin round trips + DPR/zero-size`);
