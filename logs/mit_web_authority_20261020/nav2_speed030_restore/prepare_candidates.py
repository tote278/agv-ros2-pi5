from pathlib import Path
import json,hashlib,datetime,urllib.request,yaml,copy
root=Path('/home/nhomtote/robot_ws'); out=root/'logs/mit_web_authority_20261020/nav2_speed030_restore'
h=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
base=root/'src/pi_esp32_bridge/config/nav2_conservative.yaml'
b=yaml.safe_load(base.read_text())
for speed in (.25,.30):
 c=copy.deepcopy(b)
 c['controller_server']['ros__parameters']['FollowPath']['max_vel_x']=speed
 c['controller_server']['ros__parameters']['FollowPath']['max_speed_xy']=speed
 c['velocity_smoother']['ros__parameters']['max_velocity'][0]=speed
 p=out/'candidates'/f'nav2_{int(speed*100):03d}_INACTIVE.yaml'
 p.write_text('# INACTIVE: NOT DEPLOYABLE. MCU MAPPING020 cap=0.20; no signed grant for this speed.\n# Proposed forward limits only; physical stopping/clearance NOT VERIFIED.\n'+yaml.safe_dump(c,sort_keys=False))
 c['controller_server']['ros__parameters']['FollowPath']['max_vel_x']=b['controller_server']['ros__parameters']['FollowPath']['max_vel_x']
 c['controller_server']['ros__parameters']['FollowPath']['max_speed_xy']=b['controller_server']['ros__parameters']['FollowPath']['max_speed_xy']
 c['velocity_smoother']['ros__parameters']['max_velocity'][0]=b['velocity_smoother']['ros__parameters']['max_velocity'][0]
 assert c==b
manifest=json.loads((root/'logs/manual_policy_20261017/source020_20261017T173737Z/after_sha.json').read_text())
firm={k:{'sha256':h(root/k),'matches_build_manifest':h(root/k)==v} for k,v in manifest.items() if k.startswith('firmware_candidates/') and k.endswith(('.h','.ino'))}
assert all(v['matches_build_manifest'] for v in firm.values())
binpath=root/'logs/manual_policy_20261017/source020_20261017T173737Z/arduino_build/esp32_robot.ino.bin'
assert h(binpath)=='01438bccebbd62edf4dcf612c93ec5812766eb3eb276b6094a7a3766a85801fe'
(out/'artifact_verification.json').write_text(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'firmware_source':firm,'flashed_artifact_sha256':h(binpath),'baseline_config_sha256':h(base),'candidate_sha256':{str(p.relative_to(root)):h(p) for p in (out/'candidates').glob('*.yaml')},'candidate_only_three_forward_parameters_changed':True},indent=2))
s=json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/v1/status',timeout=5))
safe={k:s.get(k) for k in ['ros_ready','mock','mode','navigation_ready','localization_state','active_goal','lifecycle_states','tf_health','rates','stop_status','selected_map']}
m=s.get('control',{}).get('command_mux',{})
safe['mux']={k:m.get(k) for k in ['phase','active_source','requested_source','lease_id','armed','last_output','healthy','graph_errors']}
safe['utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
(out/'runtime_readonly.json').write_text(json.dumps(safe,indent=2));print(json.dumps(safe,indent=2))
