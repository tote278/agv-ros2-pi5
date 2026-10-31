# TOTE AGV Mobile Controller

Android connects by HTTP to the Raspberry Pi 5. The phone needs no SSH, shell,
ROS 2 package, or terminal. Default address: `tote-pi.local`, port `8765`.

Current scope is **software ready**. The final classroom map has not been
captured and autonomous navigation has not been live-tested.

## TOTE AGV CONTROL CENTER

Primary web HMI: **http://tote-pi.local:8765/control**.
Safe browser demo: **http://tote-pi.local:8765/control?demo=1**.
The existing FastAPI service now serves this UI; no duplicate API or ROS bridge.

Real commands are **locked by default** in
`mobile_app/config/control_center.yaml`. Live operation later additionally
requires a server-side PIN/session, preview, explicit confirmation and the
existing `agv-goal-ready` readiness gate. All current PASS/READY results are
software/mock acceptance, not physical movement validation. The MIT workflow
below describes the legacy client; its live commands remain locked until a
separate operator-approved integration session. The AIA was not changed.

See [docs/CONTROL_CENTER.md](docs/CONTROL_CENTER.md) for audit findings,
realtime layers, coordinate reuse, deadman/arbitration, saved locations,
waypoints, diagnostics, security and inactive AP preparation.

## INSTALL BACKEND ON PI

```bash
cd /home/nhomtote/robot_ws
chmod +x mobile_app/install/install_mobile_api.sh
./mobile_app/install/install_mobile_api.sh
```

The installer creates `.venv` with `--system-site-packages`, installs only the
FastAPI runtime dependencies, installs the isolated systemd service, and does
not change ROS core, EKF, SLAM, bridge, LiDAR, OLED, or Nav2 configuration.

## START SERVICE

```bash
sudo systemctl start agv-mobile-api
systemctl status agv-mobile-api --no-pager
```

## CHECK STATUS

```bash
curl -s http://127.0.0.1:8765/api/v1/health
curl -s http://127.0.0.1:8765/api/v1/status | python3 -m json.tool
```

## FIND PI IP

```bash
hostname -I
```

Use either `tote-pi.local` or the first LAN IP shown.

## IMPORT AIA

In MIT App Inventor: **Projects → Import project (.aia) from my computer** and
select:

```text
/home/nhomtote/robot_ws/mobile_app/mit_app/TOTE_AGV_Controller.aia
```

Build/install on Android normally. Android and the Pi must be reachable on the
same network (or through the already configured network path).

## ENTER tote-pi.local AND CONNECT

Open **CÀI ĐẶT**, enter `tote-pi.local`, keep port `8765`, then press
**TEST CONNECTION**. Settings persist in TinyDB. Auto reconnect queries the
real health/status after Wi-Fi returns; it does not trust stale local nav state.

## MANUAL CONTROL

Open **ĐIỀU KHIỂN**. Set speed and turn sliders. Hold TIẾN/TRÁI/PHẢI/LÙI;
TouchDown sends commands every 150 ms and TouchUp immediately sends zero.
The backend deadman independently stops after the TTL. The large red STOP also
cancels a known Nav2 goal.

## VIEW MAP

Open **BẢN ĐỒ**. Pan with drag, zoom with the controls, and press **VỀ ROBOT**
to center. The view uses live `/map`; a configured saved YAML/PGM is the
fallback for localization. The default future designation point is
`maps/final_nav2_map.yaml`; the existing temporary map is intentionally not
selected as final.

## SELECT GOAL

Tap the map once. The tap only fills X/Y through the App Inventor WebViewer
JSON bridge; it never starts navigation. Set yaw numerically or with the
slider. ROS convention remains +X forward=0°, +Y left=+90°.

## SET INITIAL POSE

Review X/Y/Yaw, then press **ĐẶT VỊ TRÍ**. It is accepted only while the
backend detects localization/navigation mode and it does not claim AMCL has
converged.

## SEND GOAL

After final-map/Nav2 validation, review the selected coordinates and press
**ĐI ĐẾN ĐÍCH**. A map tap alone cannot send a goal.

## CANCEL

Press **HỦY ĐÍCH**. With no active goal the API returns cleanly.

## STOP

Press the large red **STOP** at any time the backend is reachable. Loss of
Wi-Fi also stops teleop refresh; server deadman publishes zero.

## Development and tests

```bash
mobile_app/.venv/bin/python -m pytest -q mobile_app/tests
mobile_app/.venv/bin/python mobile_app/backend/agv_mobile_api.py --mock
```

Mock mode is visibly labeled and never connects to ROS. API details and safety
errors are in [docs/API.md](docs/API.md).
