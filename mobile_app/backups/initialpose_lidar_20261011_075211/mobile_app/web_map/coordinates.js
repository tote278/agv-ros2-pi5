/* Shared tested ROS map/image math. Used by both /map and /control. */
"use strict";
(function(root) {
  const api = {
    mapToPixel(m, x, y) {
      if (!m) return null;
      const dx = x - m.origin_x, dy = y - m.origin_y;
      const c = Math.cos(m.origin_yaw), s = Math.sin(m.origin_yaw);
      const localX = c * dx + s * dy, localY = -s * dx + c * dy;
      return {x: localX / m.resolution - .5, y: m.height - localY / m.resolution - .5};
    },
    pixelToMap(m, px, py) {
      if (!m) return null;
      const localX = (px + .5) * m.resolution;
      const localY = (m.height - py - .5) * m.resolution;
      const c = Math.cos(m.origin_yaw), s = Math.sin(m.origin_yaw);
      return {x: m.origin_x + c * localX - s * localY, y: m.origin_y + s * localX + c * localY};
    },
    mapToScreen(m, view, x, y) {
      const p = api.mapToPixel(m, x, y);
      return {x:view.ox+(p.x+.5)*view.scale, y:view.oy+(p.y+.5)*view.scale};
    },
    screenToMap(m, view, x, y) {
      return api.pixelToMap(m, (x-view.ox)/view.scale-.5, (y-view.oy)/view.scale-.5);
    },
    normalizeYaw(angle) {
      const value = ((angle + 180) % 360 + 360) % 360 - 180;
      return Math.abs(value + 180) < 1e-12 && angle > 0 ? 180 : value;
    },
    robotPoint(pose, x, y) {
      // Reuse the same ROS robot-frame rotation as relative target navigation.
      return api.relativeTarget({...pose, available:true, frame:"map"}, x, y, 0);
    },
    robotGeometry(pose) {
      const polygon = vertices => vertices.map(([x,y]) => api.robotPoint(pose,x,y));
      return {
        chassis:polygon([[.07,.13],[.07,-.13],[-.07,-.13],[-.07,.13],[.07,.13]]),
        // Schematic wheel outlines within footprint; not a collision model.
        wheels:[.109,-.109].map(y=>polygon([[-.034,y-.009],[.034,y-.009],[.034,y+.009],[-.034,y+.009],[-.034,y-.009]])),
        axle:polygon([[0,-.109],[0,.109]]),
        heading:polygon([[0,0],[.20,0]]),
        arrow:polygon([[.16,.025],[.20,0],[.16,-.025]])
      };
    },
    relativeTarget(pose, dx, dy, dyaw) {
      if (!pose?.available || pose.frame !== "map") throw new Error("Cần pose mới trong frame map");
      if (![pose.x, pose.y, pose.yaw_deg, dx, dy, dyaw].every(Number.isFinite)) throw new Error("Tọa độ phải hữu hạn");
      const a = pose.yaw_deg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a);
      return {x: pose.x + c * dx - s * dy, y: pose.y + s * dx + c * dy,
              yaw_deg: api.normalizeYaw(pose.yaw_deg + dyaw), wait_sec: 0};
    }
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ToteCoordinates = api;
})(globalThis);
