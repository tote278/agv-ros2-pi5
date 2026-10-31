from pathlib import Path
p=Path(__file__).parent/'staging/mobile_app/web_control/app.js';s=p.read_text()
pos=s.index('  async function armControl(')
s=s[:pos]+'''  let webMotionSequence=0, webClaimed=false;
  function boundManual(body) {
    return {...body,connection_id:state.status?.control?.connection_id,
      command_epoch:state.status?.control?.command_epoch,sequence:++webMotionSequence};
  }
  async function releaseWeb() {
    const connection=state.status?.control?.connection_id;
    if(!webClaimed || !connection || !state.token)return;
    state.armAcknowledged=false;
    await stopManual();
    const result=await api('/api/v1/control/web_authority',{
      action:'release',connection_id:connection,command_epoch:state.status?.control?.command_epoch || 0});
    // RELEASING is not NONE; server keeps reservation until ACK/revoke.
    message('Đang STOP và trả quyền; chờ xác nhận từ server: '+result.phase);
    webClaimed=false;
  }
  async function acquireWeb() {
    if(webClaimed)return;
    const connection=state.status?.control?.connection_id;
    if(!connection || !state.token)throw new Error('Cần phiên PIN và kết nối hiện hành');
    await api('/api/v1/control/web_authority',{action:'acquire',connection_id:connection,
      command_epoch:state.status?.control?.command_epoch || 0});
    webClaimed=true;
    message('Đã yêu cầu quyền WEB; chờ STOP/authorization. Chưa ARM.');
  }
'''+s[pos:]
# Keep old explicit ARM control. Wait for server readiness; do not auto-ARM.
s=s.replace("    state.armSending=true;updateConfirmation();", "    if(!inDialog && state.status?.mode==='MAPPING'){\n      const gate=await api('/api/v1/control/state');\n      if(!gate.web_authority?.ready)throw new Error('Quyền WEB chưa READY: '+(gate.web_authority?.phase || 'NONE'));\n    }\n    state.armSending=true;updateConfirmation();",1)
s=s.replace('Math.min(.08,linear)', 'Math.min(state.status?.control?.command_mux?.command_limits?.reverse_m_s ?? .03,linear)')
s=s.replace('angular:direction==="left"?angular:direction==="right"?-angular:0,ttl_ms:350', 'angular:direction==="left"?Math.min(angular,state.status?.control?.command_mux?.command_limits?.angular_rad_s ?? 0):direction==="right"?-Math.min(angular,state.status?.control?.command_mux?.command_limits?.angular_rad_s ?? 0):0,ttl_ms:350')
s=s.replace('api("/api/v1/teleop",command)', 'api("/api/v1/teleop",boundManual(command))')
s=s.replace('api(endpoint,zero)', 'api(endpoint,force?zero:boundManual(zero))')
s=s.replace('api("/api/v1/teleop",{linear:0,angular:0})', 'api("/api/v1/teleop",boundManual({linear:0,angular:0}))')
s=s.replace('    await api("/api/v1/control/source",{source:', '    if($("commandSource").value===\'WEB\' && state.status?.mode===\'MAPPING\'){await acquireWeb();return;}\n    if(webClaimed){await releaseWeb();return;}\n    await api("/api/v1/control/source",{source:')
s=s.replace('if(document.hidden){stopManual();', 'if(document.hidden){releaseWeb().catch(error=>message(error.message));stopManual();')
s=s.replace('window.addEventListener("blur",()=>stopManual())', 'window.addEventListener("blur",()=>{releaseWeb().catch(error=>message(error.message));stopManual();})')
s=s.replace('window.addEventListener("pagehide",()=>{const active=', 'window.addEventListener("pagehide",()=>{if(webClaimed && state.token)fetch("/api/v1/control/web_authority",{method:"POST",keepalive:true,headers:{"Content-Type":"application/json","X-AGV-Token":state.token},body:JSON.stringify({action:"release",connection_id:state.status?.control?.connection_id,command_epoch:state.status?.control?.command_epoch || 0})}).catch(()=>{});const active=')
s=s.replace('b.onclick=()=>{document.querySelectorAll("[data-tab]")', 'b.onclick=()=>{if(b.dataset.tab!=="controls")releaseWeb().catch(error=>message(error.message));document.querySelectorAll("[data-tab]")')
s=s.replace('$("logout").onclick=run(async()=>{await stopManual();', '$("logout").onclick=run(async()=>{await releaseWeb();await stopManual();')
p.write_text(s)
