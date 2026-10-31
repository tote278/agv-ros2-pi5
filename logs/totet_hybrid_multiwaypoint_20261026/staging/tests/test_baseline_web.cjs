const fs=require('node:fs'),assert=require('node:assert/strict');
const old=fs.readFileSync(__dirname+'/../../baseline/mobile_app/web_control/app.js','utf8'),now=fs.readFileSync(__dirname+'/../mobile_app/web_control/app.js','utf8');
function fn(text,name){const match=text.match(new RegExp('^  (?:async )?function '+name+'\\([^]*?^  }','m'));assert.ok(match,name);return match[0];}
for(const name of ['execute','preview','connect','consume','refreshMap','drawRobot','stopManual','controlHeartbeat'])assert.equal(fn(now,name),fn(old,name),name+' baseline behavior source changed');
console.log('8 baseline Web source-parity assertions PASS (Goal/pose/STOP/map/WS/drawing/heartbeat).');
