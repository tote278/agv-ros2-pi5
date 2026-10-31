const assert=require('node:assert/strict');
const {Draft}=require('../mobile_app/web_control/mission.js');
let d=new Draft();d.add({x:1,y:2,yaw_deg:30});d.add({x:2,y:3,yaw_deg:60});d.move(1,-1);assert.equal(d.points[0].x,2);
let rev=d.revision;d.edit(0,{x:4,y:2,yaw_deg:90});assert.equal(d.acceptPreview({preview_id:'old'},rev),false);
d.acceptPreview({preview_id:'new'},d.revision);assert.equal(d.preview.preview_id,'new');d.remove(1);assert.equal(d.preview,null);
d.received({state:'RUNNING_WAYPOINT'});assert.throws(()=>d.add({x:0,y:0,yaw_deg:0}));
d.received({state:'CANCELED'});d.add({x:0,y:0,yaw_deg:0});assert.equal(d.points.length,2);
assert.throws(()=>d.edit(0,{x:NaN,y:0,yaw_deg:0}));
console.log('7 mission UI assertions PASS; no HTTP/ROS/motor connections');
