# Final test evidence — 2026-10-11 16:02 UTC

Offline only, fake serial / NO_ROS adapters; no production control request.

Command:

```bash
source ./agv_env.sh
mobile_app/.venv/bin/python -m pytest -q mobile_app/tests src/pi_esp32_bridge/test
```

Actual final output: **253 passed, 1 warning in 11.70s**.
Warning: Starlette TestClient anyio BlockingPortal deprecated.

Build: `colcon build --symlink-install --packages-select pi_esp32_bridge`:
actual final **1 package finished [4.44s]**, installed import PASS.
Python compileall/Node --check PASS.

JS actual outputs:

- SHARED COORDINATES PASS.
- SCREEN/MAP PASS75 corners/centers.
- CHASSIS/YAW/SCREEN PASS720 points.
- LASER/COSTMAP PASS48 yaw/zoom/pan cases.
- Yaw/zoom/pan/origin PASS180 +DPR/zero-size.

Full Chromium JSON/screen captures:

- `browser_pose_final/browser_report.json`: pose workflow PASS.
- `browser_arm_final/browser_report.json`: ARM/STOP/timeout/refresh PASS.
- `browser_production_final/browser_report.json`: production GET-only PASS;
  no map/TF, live motion/sonar NOT_TESTED, production_commands_sent NONE.

Five resolutions1920×1080,1440×900,1366×768,390×844,412×915; DPR1.25.
Fixture workflow isolated/reset before each run, fixture process terminated.
Actual sonar -1 earlier / UNAVAILABLE after outside reboot is NOT a sonar PASS.
No Bridge restart or firmware flash. Guard source built, hardware commissioning
default false, production ARM blocked. API active, no Nav2/Bridge/tmux runtime.

Map current checksum (not modified by Codex):

- YAML be5ce56df18a8f51b77075f316181d576f3d1a9a4b9432c519a3e6bdf61d2e03
- PGM 5da55e4f3deb478ae665abffa6327690892bf1115d652e3eb39b614698c89042
