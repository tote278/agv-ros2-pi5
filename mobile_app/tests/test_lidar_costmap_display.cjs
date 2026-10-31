'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const C=require('../web_map/coordinates.js');
assert.equal(C.costmapClass(100),'lethal');assert.equal(C.costmapClass(99),'inscribed');
for(const v of [1,20,60,98])assert.equal(C.costmapClass(v),'inflation');
for(const v of [-1,0])assert.equal(C.costmapClass(v),'none');
const nominal=C.lidarStyle('medium',95,true,3,3);
assert.equal(nominal.size,3.5);assert.equal(nominal.opacity,.95);assert.equal(nominal.color,'#00e5ff');
assert.ok(C.lidarStyle('large',70,false,3,3).size>nominal.size);
let cases=0;
for(const yaw of [0,90,-90,180])for(const scale of [.1,1,3,30])for(const origin of [0,.45,Math.PI]) {
 const m={width:104,height:105,resolution:.05,origin_x:-1.457,origin_y:-3.192,origin_yaw:origin};
 const view={scale,ox:81,oy:-21},robot={x:.5,y:-.2,yaw_deg:yaw};
 // Scan has already been transformed to map by backend. Never rotate it twice.
 const laser=C.robotPoint(robot,.7,-.3),s=C.mapToScreen(m,view,laser.x,laser.y);
 const back=C.screenToMap(m,view,s.x,s.y);
 assert.ok(Math.hypot(back.x-laser.x,back.y-laser.y)<1e-10);
 const corners=C.cellCorners(laser.x,laser.y,.05,yaw);
 assert.ok(Math.abs(Math.hypot(corners[1].x-corners[0].x,corners[1].y-corners[0].y)-.05)<1e-12);
 const style=C.lidarStyle('medium',95,true,scale,1);assert.ok(style.size>=2&&style.size<=6);
 cases++;
}
const app=fs.readFileSync(path.join(__dirname,'../web_control/app.js'),'utf8');
assert.ok(app.indexOf('drawCostmap("global_costmap"')<app.indexOf('const style=C.lidarStyle'));
console.log(`LASER/COSTMAP: PASS ${cases} yaw/zoom/pan cases, native cell width, separate cost classes, laser after costmaps`);
