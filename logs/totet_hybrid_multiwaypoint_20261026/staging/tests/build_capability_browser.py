from pathlib import Path
import re
p=Path(__file__).parent;web=p.parent/'mobile_app/web_control'
app=(web/'app.js').read_text();index=(web/'index.html').read_text()
helper=app.split('// BEGIN MISSION CAPABILITY GATE')[1].split('// END MISSION CAPABILITY GATE')[0]
select=re.search(r'<select id="mapMode".*?</select>',index).group()
template=re.search(r'<template id="missionModeTemplate">.*?</template>',index).group()
head='''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="../mobile_app/web_control/style.css"><body><h1>MOCK OFFLINE — Capability OFF / ON</h1><p>API in-memory, không Pi/ROS/motor.</p>'''+select+template+'''<input id="goalX" value="1"><input id="goalY" value="1"><input id="goalYaw" value="0"><section id="host"></section><pre id="result">RUNNING</pre><script>'''
js=r'''
const checks=[],check=(name,ok)=>{if(!ok)throw Error(name);checks.push(name);};
let ctx={token:null,authenticated:false,available:true,backend:'MOCK_BOOT',socket:{}},supported=false,calls=[],ui=null,polls=[],scripts=0,confirms=0,failure=null;
window.setInterval=f=>(polls.push(f),polls.length);window.clearInterval=()=>{};window.confirm=()=>{confirms++;return true;};
const $=id=>document.getElementById(id),run=f=>async e=>f(e);let backend={state:'IDLE',waypoints:[]};
const api=async(path,body)=>{calls.push({path,body});if(failure)throw Error(failure);
if(path==='/api/v1/health')return {backend_id:'MOCK_BOOT',features:{multi_waypoint:{supported,api_version:1}}};
if(path.endsWith('/preview'))return {preview_id:'MOCK_PREVIEW',segments:[{path:body.points,length_m:3}],length_m:3};
if(path.endsWith('/start')){backend={state:'RUNNING_WAYPOINT',completed:0,index:0,home:{x:0,y:0,yaw_deg:0},waypoints:ui.draft.points.map((p,i)=>({...p,status:i?'PENDING':'RUNNING'}))};return backend;}
return {mission:backend,grants_motion:false};};
const gate=createMissionCapabilityGate({context:()=>({...ctx}),api,
load:()=>{if(window.TotetMissionUI)return Promise.resolve(window.TotetMissionUI);return new Promise((resolve,reject)=>{scripts++;const s=document.createElement('script');s.src='../mobile_app/web_control/mission.js';s.onload=()=>resolve(window.TotetMissionUI);s.onerror=reject;document.body.append(s);});},
mount:(module,initial,onUnavailable)=>{ui=module.mount({api,run,message:()=>{},selectMode:mode=>{$('mapMode').value=mode;},host:$('host'),initial:initial.mission,onUnavailable,stop:async()=>{}});return ui;},
show:()=>{$('mapMode').append($('missionModeTemplate').content.firstElementChild.cloneNode(true));},
hide:()=>{$('mapMode').querySelector('[value="mission"]')?.remove();if(!$('mapMode').value)$('mapMode').value='pan';}});
(async()=>{try{
await gate.refresh();check('OFF before login no module/panel/polling',scripts===0&&!$('missionPanel')&&polls.length===0);
ctx.token='SYNTHETIC_ONLY';ctx.authenticated=true;await gate.refresh();for(let i=0;i<10;i++)await gate.refresh();
check('OFF after login baseline modes only',[...$('mapMode').options].map(x=>x.value).join(',')==='pan,goal,initial,measure');
check('OFF no mission API404 polling',calls.every(c=>c.path==='/api/v1/health')&&calls.length===1&&scripts===0);
supported=true;ctx.socket={};await gate.refresh();check('ON capability/auth mounts actual module',scripts===1&&!!$('missionPanel')&&!!$('mapMode').querySelector('[value="mission"]'));
check('ON full mission controls exist',['missionNew','missionAdd','missionReturn','missionPreview','missionStart','missionCancel','missionStop','missionHistory'].every(id=>!!$(id)));
for(let i=0;i<30;i++)ui.add({x:i%5,y:Math.floor(i/5),yaw_deg:i});let denied=false;try{ui.add({x:1,y:1,yaw_deg:0});}catch(_){denied=true;}
check('30 waypoint limit retained',ui.draft.points.length===30&&denied);
await $('missionNew').onclick();[3,1,2].forEach(x=>ui.add({x,y:0,yaw_deg:0}));
check('operator order preserved',ui.draft.points.map(p=>p.x).join(',')==='3,1,2');
$('missionReturn').value='POSE';$('missionReturn').onchange();await $('missionPreview').onclick();check('whole preview does not start',!!ui.draft.preview&&!calls.some(c=>c.path.endsWith('/start')));
await $('missionStart').onclick();await $('missionStart').onclick();check('one confirmation one mission start',confirms===1&&calls.filter(c=>c.path.endsWith('/start')).length===1);
check('progress HOME results visible',$('missionProgress').textContent.includes('HOME')&&$('missionResults').textContent.includes('RUNNING'));
failure='HTTP 503';await polls.at(-1)();check('mission API failure removes panel/mode',!$('missionPanel')&&!$('mapMode').querySelector('[value="mission"]'));
failure=null;const count=calls.length;await gate.refresh();check('failed context does not poll/remount',calls.length===count&&!$('missionPanel'));
ctx.socket={};backend={...backend,state:'PAUSED_NEEDS_OPERATOR',reason:'MOCK_CONNECTION_LOST'};await gate.refresh();check('reconnect never auto start',calls.filter(c=>c.path.endsWith('/start')).length===1&&confirms===1);
ui.stopPolling();check('baseline goal and initial modes remain available',!!$('mapMode').querySelector('[value="goal"]')&&!!$('mapMode').querySelector('[value="initial"]'));
$('result').textContent=JSON.stringify({pass:true,checks,mock:true,production_requests:0,module_scripts_loaded:scripts});
}catch(error){$('result').textContent=JSON.stringify({pass:false,error:error.message,checks});}})();
'''
(p/'capability_browser.html').write_text(head+helper+js+'</script></body></html>')
