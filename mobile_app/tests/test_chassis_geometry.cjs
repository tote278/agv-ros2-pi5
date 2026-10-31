"use strict";
const assert=require("node:assert/strict"),C=require("../web_map/coordinates.js");
let cases=0;
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-10,`${a} != ${b}`);
for(const yaw of [0,90,-90,180,-180,270]) {
  const pose={x:.52,y:-.31,yaw_deg:yaw},g=C.robotGeometry(pose),a=yaw*Math.PI/180;
  near(g.heading[1].x-pose.x,.2*Math.cos(a));near(g.heading[1].y-pose.y,.2*Math.sin(a));
  near(Math.hypot(g.chassis[1].x-g.chassis[2].x,g.chassis[1].y-g.chassis[2].y),.14);
  near(Math.hypot(g.chassis[0].x-g.chassis[1].x,g.chassis[0].y-g.chassis[1].y),.26);
  for(const origin_yaw of [0,.3,Math.PI/2])for(const view of [{scale:3,ox:20,oy:-30},{scale:7.4,ox:-45,oy:88}]) {
    const m={width:104,height:105,resolution:.05,origin_x:-1.457,origin_y:-3.192,origin_yaw};
    for(const p of [...g.chassis,...g.heading,...g.arrow,...g.wheels.flat()]) {
      const screen=C.mapToScreen(m,view,p.x,p.y),restored=C.screenToMap(m,view,screen.x,screen.y);
      near(restored.x,p.x);near(restored.y,p.y);cases++;
    }
    if(origin_yaw===0) {
      const start=C.mapToScreen(m,view,pose.x,pose.y),end=C.mapToScreen(m,view,g.heading[1].x,g.heading[1].y);
      near(end.x-start.x,.2*Math.cos(a)/m.resolution*view.scale);
      near(end.y-start.y,-.2*Math.sin(a)/m.resolution*view.scale);
    }
  }
}
console.log(`CHASSIS / YAW / SCREEN ROUND-TRIP: PASS (${cases} points)`);
