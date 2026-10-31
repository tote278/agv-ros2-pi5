from pathlib import Path
p=Path(__file__).parent;s=(p.parent/'mobile_app/web_control/app.js').read_text()
a=s.index('  canvas.addEventListener("pointerdown"');b=s.index('  canvas.addEventListener("wheel"',a)
handlers=s[a:b]
html='''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="../mobile_app/web_control/style.css"><body><h1>MOCK OFFLINE — Integration review</h1><p>Không API/ROS/robot thật</p><canvas id="map" width="400" height="180"></canvas><select id="mapMode"><option value="mission">mission</option></select><input id="goalX" value="1"><input id="goalY" value="2"><input id="goalYaw" value="0"><div id="cursor"></div><button id="centerRobot"></button><section id="host"></section><pre id="result">RUNNING</pre><script src="../mobile_app/web_control/mission.js"></script><script>
let poller;window.setInterval=f=>(poller=f,1);window.clearInterval=()=>{};
const $=id=>document.getElementById(id),run=f=>async e=>f(e),message=()=>{},state={touches:new Map(),ox:0,oy:0,mapNeedsReload:false,initStage:0};
const canvas=$('map');canvas.setPointerCapture=()=>{};
const screenToMap=(x,y)=>({x:x/100,y:-y/100}),fmt=(x,n)=>x.toFixed(n),displayStatus=()=>null,number=id=>Number($(id).value);
const C={headingFromMapPoints:(a,b,f)=>Math.hypot(b.x-a.x,b.y-a.y)>1e-6?Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI:f};
const zoom=()=>{},setInitial=()=>{throw Error('Initial Pose modified');},setFields=()=>{throw Error('single Goal modified');};
let backend={state:'IDLE',waypoints:[]},calls=[],confirms=0;window.confirm=()=>{confirms++;return true;};
const api=async(route,body)=>{calls.push({route,body});if(route.endsWith('/preview'))return {preview_id:'mock',segments:[{path:body.points,length_m:3}],length_m:3};if(route.endsWith('/start')){backend={state:'RUNNING_WAYPOINT',mission_id:'mock',index:0,completed:0,home:{x:0,y:0,yaw_deg:20},waypoints:[...missionUI.draft.points.map((p,i)=>({...p,status:i?'PENDING':'RUNNING'})),{x:0,y:0,yaw_deg:20,is_home:true,status:'PENDING'}]};return backend;}if(route.endsWith('/cancel')){backend={...backend,state:'CANCELED',waypoints:backend.waypoints.map(w=>({...w,status:w.status==='SUCCEEDED'?'SUCCEEDED':'CANCELED'}))};return backend;}return {mission:backend};};
const missionUI=TotetMissionUI.mount({api,run,message,selectMode:()=>{},host:$('host'),stop:()=>api('/api/v1/stop',{})});
'''+handlers+r'''
(async()=>{let checks=[];const check=(name,value)=>{if(!value)throw Error(name);checks.push(name);};
try{
function drag(x,y,xx,yy,id){for(const [type,a,b] of [['pointerdown',x,y],['pointermove',xx,yy],['pointerup',xx,yy]])canvas.dispatchEvent(new PointerEvent(type,{clientX:a,clientY:b,pointerId:id,button:0}));}
drag(100,100,100,20,1);drag(200,100,250,100,2);await Promise.resolve();
check('actual app pointer handlers choose two points and heading',missionUI.draft.points.length===2&&missionUI.draft.points[0].yaw_deg===90&&missionUI.draft.points[0].x===1);
let input=$('missionRows').querySelector('input');input.focus();input.value='1.25';backend={state:'EDITING',waypoints:[]};await poller();check('poll preserves focused coordinate input',document.activeElement===input&&input.value==='1.25');await input.onchange();input.blur();check('coordinate edit applied',missionUI.draft.points[0].x===1.25);
await $('missionRows').querySelectorAll('button')[1].onclick();check('reorder',missionUI.draft.points[0].x===2);
await $('missionRows').querySelectorAll('button')[2].onclick();check('remove',missionUI.draft.points.length===1);
await $('missionAdd').onclick();check('add XYZ',missionUI.draft.points.length===2);
$('missionReturn').value='POSE';$('missionReturn').onchange();await $('missionPreview').onclick();check('whole preview no goal',missionUI.draft.preview&&calls.filter(c=>c.route.endsWith('/start')).length===0);
await $('missionStart').onclick();await $('missionStart').onclick();check('one confirmation one start',confirms===1&&calls.filter(c=>c.route.endsWith('/start')).length===1);
check('running row and HOME visible',$('missionResults').textContent.includes('RUNNING')&&$('missionResults').textContent.includes('HOME'));
backend={...backend,completed:1,index:1,waypoints:backend.waypoints.map((w,i)=>({...w,status:i===0?'SUCCEEDED':i===1?'RUNNING':'PENDING'}))};await poller();check('waypoint result telemetry visible',$('missionResults').textContent.includes('SUCCEEDED'));
await $('missionCancel').onclick();check('cancel route',calls.some(c=>c.route.endsWith('/cancel')));await $('missionStop').onclick();check('official STOP route',calls.some(c=>c.route==='/api/v1/stop'));
check('no credentials/ARM/source requests',calls.every(c=>!/\/(arm|source|review|login)(?:\/|$)/.test(c.route)));
check('responsive panel within viewport',$('missionPanel').getBoundingClientRect().right<=innerWidth+2);
$('result').textContent=JSON.stringify({pass:true,checks,mock:true,no_network:true});
}catch(e){$('result').textContent=JSON.stringify({pass:false,error:e.message,checks});}
})();</script></body></html>'''
(p/'browser_review.html').write_text(html)
