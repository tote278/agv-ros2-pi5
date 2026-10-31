"use strict";

const canvas = document.getElementById("mapCanvas");
const ctx = canvas.getContext("2d", { alpha: false });
const ui = Object.fromEntries([
  "onlineDot", "connectionText", "modeText", "navText", "poseText", "yawText",
  "selectedX", "selectedY", "yawRange", "yawOutput", "mapMessage"
].map(id => [id, document.getElementById(id)]));

const state = {
  image: null, meta: null, status: null, selected: null,
  scale: 1, offsetX: 0, offsetY: 0, fitted: false,
  pointer: null, moved: false, eventSequence: 0, online: false
};
const requestedMapMs = Number(new URLSearchParams(location.search).get("map_ms"));
const mapRefreshMs = Number.isFinite(requestedMapMs)
  ? Math.max(500, Math.min(10000, requestedMapMs)) : 1500;

function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const rect = canvas.getBoundingClientRect();
  canvas.width = Math.round(rect.width * dpr);
  canvas.height = Math.round(rect.height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw();
}

function fitMap() {
  if (!state.image) return;
  const rect = canvas.getBoundingClientRect();
  state.scale = Math.min(rect.width / state.image.width, rect.height / state.image.height) * .92;
  state.offsetX = (rect.width - state.image.width * state.scale) / 2;
  state.offsetY = (rect.height - state.image.height * state.scale) / 2;
  state.fitted = true;
  draw();
}

function mapToPixel(x, y) {
  return ToteCoordinates.mapToPixel(state.meta, x, y);
}

function pixelToMap(px, py) {
  return ToteCoordinates.pixelToMap(state.meta, px, py);
}

function screenToImage(clientX, clientY) {
  const rect = canvas.getBoundingClientRect();
  return {
    x: (clientX - rect.left - state.offsetX) / state.scale,
    y: (clientY - rect.top - state.offsetY) / state.scale
  };
}

function imageToScreen(point) {
  return { x: state.offsetX + point.x * state.scale, y: state.offsetY + point.y * state.scale };
}

function drawMarker(point, color, radius = 8) {
  const p = imageToScreen(point);
  ctx.save();
  ctx.shadowColor = color; ctx.shadowBlur = 12;
  ctx.fillStyle = color; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(p.x, p.y, radius, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  ctx.restore();
}

function drawRobot() {
  const pose = state.status?.pose;
  if (!pose?.available || pose.frame !== "map") return;
  const centerPx = mapToPixel(pose.x, pose.y);
  if (!centerPx) return;
  const center = imageToScreen(centerPx);
  const yaw = pose.yaw_deg * Math.PI / 180;
  const corners = [[.07,.13],[.07,-.13],[-.07,-.13],[-.07,.13]].map(([x,y]) => {
    const mx = pose.x + Math.cos(yaw)*x - Math.sin(yaw)*y;
    const my = pose.y + Math.sin(yaw)*x + Math.cos(yaw)*y;
    return imageToScreen(mapToPixel(mx,my));
  });
  ctx.save();
  ctx.fillStyle = "rgba(39,212,255,.28)"; ctx.strokeStyle = "#27d4ff"; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(corners[0].x,corners[0].y);
  corners.slice(1).forEach(p => ctx.lineTo(p.x,p.y)); ctx.closePath(); ctx.fill(); ctx.stroke();
  const arrowLength = Math.max(24, .24 / state.meta.resolution * state.scale);
  const imageYaw = -(yaw - state.meta.origin_yaw);
  const end = {x:center.x + Math.cos(imageYaw)*arrowLength, y:center.y + Math.sin(imageYaw)*arrowLength};
  ctx.strokeStyle = "#ff566d"; ctx.fillStyle = "#ff566d"; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(center.x,center.y); ctx.lineTo(end.x,end.y); ctx.stroke();
  ctx.beginPath(); ctx.arc(center.x,center.y,5,0,Math.PI*2); ctx.fill();
  ctx.restore();
}

function draw() {
  const rect = canvas.getBoundingClientRect();
  ctx.fillStyle = "#07131f"; ctx.fillRect(0, 0, rect.width, rect.height);
  ctx.strokeStyle = "rgba(44,102,135,.12)"; ctx.lineWidth = 1;
  for (let x=0; x<rect.width; x+=24) { ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,rect.height); ctx.stroke(); }
  for (let y=0; y<rect.height; y+=24) { ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(rect.width,y); ctx.stroke(); }
  if (!state.image) return;
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(state.image, state.offsetX, state.offsetY,
                state.image.width * state.scale, state.image.height * state.scale);
  if (state.status?.active_goal) {
    const goal = mapToPixel(state.status.active_goal.x, state.status.active_goal.y);
    if (goal) drawMarker(goal, "#ffbd46", 7);
  }
  if (state.selected) drawMarker(mapToPixel(state.selected.x, state.selected.y), "#3787ff", 7);
  drawRobot();
}

function emitSelection() {
  if (!state.selected) return;
  const payload = JSON.stringify({
    event: "goal_selected", sequence: ++state.eventSequence,
    x: Number(state.selected.x.toFixed(4)), y: Number(state.selected.y.toFixed(4)),
    yaw_deg: Number(ui.yawRange.value)
  });
  if (window.AppInventor?.setWebViewString) window.AppInventor.setWebViewString(payload);
}

function selectAt(clientX, clientY) {
  if (!state.meta) return;
  const imagePoint = screenToImage(clientX, clientY);
  if (imagePoint.x < 0 || imagePoint.y < 0 || imagePoint.x >= state.meta.width || imagePoint.y >= state.meta.height) return;
  state.selected = pixelToMap(imagePoint.x, imagePoint.y);
  ui.selectedX.textContent = `X ${state.selected.x.toFixed(3)}`;
  ui.selectedY.textContent = `Y ${state.selected.y.toFixed(3)}`;
  emitSelection(); draw();
}

function zoomAt(factor, clientX, clientY) {
  if (!state.image) return;
  const before = screenToImage(clientX, clientY);
  state.scale = Math.max(.08, Math.min(20, state.scale * factor));
  const rect = canvas.getBoundingClientRect();
  state.offsetX = clientX - rect.left - before.x * state.scale;
  state.offsetY = clientY - rect.top - before.y * state.scale;
  draw();
}

canvas.addEventListener("pointerdown", event => {
  canvas.setPointerCapture(event.pointerId);
  state.pointer = { id:event.pointerId, x:event.clientX, y:event.clientY,
                    ox:state.offsetX, oy:state.offsetY };
  state.moved = false;
});
canvas.addEventListener("pointermove", event => {
  if (!state.pointer || state.pointer.id !== event.pointerId) return;
  const dx = event.clientX-state.pointer.x, dy = event.clientY-state.pointer.y;
  if (Math.hypot(dx,dy) > 7) state.moved = true;
  if (state.moved) { state.offsetX=state.pointer.ox+dx; state.offsetY=state.pointer.oy+dy; draw(); }
});
canvas.addEventListener("pointerup", event => {
  if (state.pointer && !state.moved) selectAt(event.clientX,event.clientY);
  state.pointer = null;
});
canvas.addEventListener("wheel", event => {
  event.preventDefault(); zoomAt(event.deltaY < 0 ? 1.18 : .84, event.clientX, event.clientY);
}, {passive:false});

document.getElementById("zoomIn").onclick = () => {
  const r=canvas.getBoundingClientRect(); zoomAt(1.25,r.left+r.width/2,r.top+r.height/2);
};
document.getElementById("zoomOut").onclick = () => {
  const r=canvas.getBoundingClientRect(); zoomAt(.8,r.left+r.width/2,r.top+r.height/2);
};
document.getElementById("centerRobot").onclick = () => {
  const pose=state.status?.pose;
  if (!pose?.available || pose.frame!=="map") return;
  const p=mapToPixel(pose.x,pose.y), r=canvas.getBoundingClientRect();
  state.offsetX=r.width/2-p.x*state.scale; state.offsetY=r.height/2-p.y*state.scale; draw();
};
ui.yawRange.oninput = () => { ui.yawOutput.textContent=`${ui.yawRange.value}°`; emitSelection(); };

async function refreshStatus() {
  try {
    const response = await fetch("/api/v1/status", {cache:"no-store"});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    state.status = await response.json(); state.online = true;
    ui.onlineDot.className="dot online";
    ui.connectionText.textContent=state.status.mock ? "ONLINE · MOCK" : "ONLINE";
    ui.connectionText.style.color=state.status.mock ? "#ffbd46" : "#36df8b";
    ui.modeText.textContent=state.status.mode;
    ui.navText.textContent=state.status.nav_state;
    const p=state.status.pose;
    ui.poseText.textContent=p?.available ? `${p.x.toFixed(2)}, ${p.y.toFixed(2)}` : "—";
    ui.yawText.textContent=p?.available ? `${p.yaw_deg.toFixed(1)}°` : "—";
    draw();
  } catch (error) {
    state.online=false; ui.onlineDot.className="dot offline";
    ui.connectionText.textContent="OFFLINE"; ui.connectionText.style.color="#ff4e64";
  }
}

async function refreshMap() {
  try {
    const response=await fetch("/api/v1/map/meta",{cache:"no-store"});
    if(!response.ok) throw new Error("Map unavailable");
    const meta=await response.json();
    if(!state.meta || meta.revision!==state.meta.revision) {
      const image=new Image();
      image.onload=()=>{ state.image=image; state.meta=meta; ui.mapMessage.hidden=true; if(!state.fitted) fitMap(); else draw(); };
      image.onerror=()=>{ ui.mapMessage.hidden=false; ui.mapMessage.textContent="Không tải được ảnh map"; };
      image.src=`/api/v1/map/image.png?r=${encodeURIComponent(meta.revision)}`;
    }
  } catch(error) { ui.mapMessage.hidden=false; ui.mapMessage.textContent="Chưa có bản đồ"; }
}

window.addEventListener("resize", resize);
resize(); refreshStatus(); refreshMap();
setInterval(refreshStatus, 500);
setInterval(refreshMap, mapRefreshMs);
