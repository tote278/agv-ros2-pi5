from pathlib import Path
p=Path('start_nav2_tmux.sh');s=p.read_text();needle='UART_ONLY=0\n';assert needle in s
block='''
# V3.2: reuse the running EKF/LiDAR/Bridge/MUX core, never reopen its USB ports.
if [ "$#" -eq 0 ] && { tmux has-session -t agv-map-ekf 2>/dev/null || tmux has-session -t agv-core 2>/dev/null; }; then
    set -- --reuse-core "$(python3 "$MAP_TOOL" path)"
fi
if [ "${1:-}" = "--reuse-core" ]; then
    [ "$#" -eq 2 ] || { echo 'Usage: agv-nav --reuse-core /absolute/map.yaml'; exit 2; }
    MAP="$(realpath -e -- "$2")"
    python3 "$MAP_TOOL" validate "$MAP" >/dev/null
    tmux has-session -t agv-nav 2>/dev/null && { echo '[REFUSED] agv-nav already exists; inspect its owner'; exit 2; }
    source "$WS/agv_env.sh"
    source "$WS/logs/mit_web_authority_20261020/nav2_completion/install/setup.bash"
    python3 - <<'CHECK'
import json,urllib.request
s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=3));c=s['control'];m=c['command_mux']
assert s['ros_ready'] and c['armed'] is False and c.get('source_owner') is None
assert m['available'] and m['armed'] is False and m['last_output']==[0.,0.] and not m['graph_errors']
assert all(m.get(k) is None for k in ('active_source','requested_source','lease_id'))
assert s['robot_safety']['fresh'] and s['robot_safety']['status']['core_telemetry_fresh']
CHECK
    # Explicit STOP through the existing MUX, checked once with no authority grant.
    python3 "$WS/logs/mapping_static_20261020/one_stop_handshake.py" > "$WS/logs/mit_web_authority_20261020/nav2_completion/transition_stop.json"
    python3 - <<'CHECK'
import json,time
r=json.load(open('/home/nhomtote/robot_ws/logs/mapping_static_20261020/one_stop_result.json'))
assert r['result']=='STOP_HANDSHAKE_PASS' and time.monotonic()-r['after']['stop_transaction']['last_stop_ack_mono']<=5
CHECK
    if tmux has-session -t agv-map-ekf 2>/dev/null; then
        tmux send-keys -t agv-map-ekf:9 C-c
        for _ in $(seq 1 30); do
            pgrep -f '/lib/slam_toolbox/async_slam_toolbox_node' >/dev/null || break
            sleep .2
        done
        pgrep -f '/lib/slam_toolbox/async_slam_toolbox_node' >/dev/null && { echo '[REFUSED] SLAM owner still active'; exit 2; }
        tmux rename-session -t agv-map-ekf agv-core
    fi
    tmux has-session -t agv-core
    python3 "$MAP_TOOL" select "$MAP" >/dev/null
    tmux new-session -d -s agv-nav -n shell -c "$WS"
    tmux new-window -d -t agv-nav:3 -n nav2 -c "$WS"
    tmux new-window -d -t agv-nav:4 -n lifecycle -c "$WS"
    NAV_ENV="source $WS/agv_env.sh; source $WS/logs/mit_web_authority_20261020/nav2_completion/install/setup.bash"
    tmux send-keys -t agv-nav:3 "$NAV_ENV; ros2 launch pi_esp32_bridge nav2_conservative.launch.py map:=$MAP use_sim_time:=false params_file:=$WS/src/pi_esp32_bridge/config/nav2_conservative.yaml command_output:=/command/nav2_raw" C-m
    tmux send-keys -t agv-nav:4 "$NAV_ENV; bash $WS/nav2_activate.sh" C-m
    echo '[STATIC NAVIGATION] Existing core kept; SLAM stopped. AMCL requires operator actual initial pose. No ARM/Goal.'
    [ "${AGV_NO_ATTACH:-0}" = 1 ] && exit 0
    tmux attach -t agv-nav
    exit 0
fi
if [ "$#" -eq 0 ] && ! tmux has-session -t agv-nav 2>/dev/null; then
    echo '[REFUSED] V3 requires existing core. Start agv-map-ekf statically with MOTOR OFF, then agv-nav --reuse-core MAP.yaml.'
    exit 2
fi
'''
s=s.replace(needle,needle+block,1);p.write_text(s)
p=Path('mobile_app/web_control/app.js');s=p.read_text().replace('let webMotionSequence=0, webClaimed=false;','let webMotionSequence=0, webClaimed=false, webClaimedSource="WEB";')
s=s.replace('webClaimed=true;\n    message(', 'webClaimed=true;webClaimedSource="WEB";\n    message(',1)
needle='    await api("/api/v1/control/source",{source:$("commandSource").value || null,command_epoch:state.status?.control?.command_epoch || 0});'
s=s.replace(needle,needle+'''\n    if($("commandSource").value==='NAV2'){webClaimed=true;webClaimedSource='NAV2';message('NAV2: chờ STOP / signed navigation receipt / SELECTED; chưa ARM.');}''')
s=s.replace('if(b.dataset.tab!=="controls")releaseWeb()', 'if(webClaimedSource===\'NAV2\'?!["navigation","map","controls"].includes(b.dataset.tab):b.dataset.tab!=="controls")releaseWeb()')
p.write_text(s)
