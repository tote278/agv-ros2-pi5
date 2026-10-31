'use strict';
const assert=require('node:assert/strict'),C=require('../web_map/coordinates.js');
let cases=0;
for(const angle of [0,Math.PI/2,-Math.PI/2,.37,Math.PI]) {
 const m={width:104,height:105,resolution:.05,origin_x:-1.457,origin_y:-3.192,origin_yaw:angle};
 for(const view of [{scale:1,ox:0,oy:0},{scale:5.3,ox:-82.9,oy:134.2},{scale:.43,ox:219,oy:-71}]) {
  for(const [x,y] of [[0,0],[103,0],[0,104],[103,104],[51.5,52]]) {
   const map=C.pixelToMap(m,x,y),s=C.mapToScreen(m,view,map.x,map.y),back=C.screenToMap(m,view,s.x,s.y);
   assert.ok(Math.hypot(back.x-map.x,back.y-map.y)<1e-10);
   assert.ok(Math.abs(s.x-(view.ox+(x+.5)*view.scale))<1e-9);
   assert.ok(Math.abs(s.y-(view.oy+(y+.5)*view.scale))<1e-9);cases++;
  }
 }
}
console.log(`SCREEN/MAP: PASS ${cases} corners/centers with origin yaw, zoom, pan; pixel-center alignment`);
