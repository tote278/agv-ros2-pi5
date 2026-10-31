#!/usr/bin/env python3
"""Controlled BT goal-topic isolation. Default check-only; never ARM/Goal/STOP.

Apply resets only the navigation lifecycle group, replaces one BT process,
starts that group again and reloads only API. Core/map_server/AMCL stay running.
"""
import argparse,json,os,shlex,signal,subprocess,time,urllib.request
from pathlib import Path
ROOT=Path('/home/nhomtote/robot_ws');OUT=ROOT/'logs/rviz_protected_goal_20261024'
NAV=['controller_server','smoother_server','planner_server','behavior_server','bt_navigator','velocity_smoother']


def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/'+path,timeout=5) as response:return json.load(response)


def check_safe(s,c):
    control=s.get('control') or {};mux=control.get('command_mux') or {}
    if (s.get('command_state') not in ('IDLE','STOPPED') or s.get('nav_state') in ('NAVIGATING','UNKNOWN')
            or s.get('active_goal') or s.get('cancel_pending') or control.get('sequence_count')
            or control.get('armed') is not False or mux.get('armed') is not False
            or not mux.get('available') or mux.get('last_output')!=[0.,0.]
            or mux.get('active_source') or mux.get('requested_source') or mux.get('lease_id')
            or c.get('web_authority',{}).get('phase')!='NONE'):
        raise RuntimeError('REFUSED: cần operator STOP acknowledgment/IDLE, noowner, DISARMED, ZERO, noGoal; agent không tự STOP/xóaFAULT.')
    for key in ('pwm_left','pwm_right'):
        v=s.get('esp32',{}).get('telemetry',{}).get(key,{})
        if v.get('available') is not True or v.get('value')!=0 or not isinstance(v.get('age_sec'),(float,int)) or v['age_sec']>.5:
            raise RuntimeError('REFUSED: PWM ZERO cần telemetry mới.')


def processes():
    found={}
    for path in Path('/proc').glob('[0-9]*/cmdline'):
        try:argv=path.read_bytes().decode().rstrip('\x00').split('\x00')
        except (OSError,UnicodeError):continue
        executable=next((v for v in argv[:2] if '/lib/' in v),'')
        if executable:
            for name in ['bt_navigator','map_server','amcl','cmd_vel_usb','command_arbiter','nav2_command_input','ekf_node','sllidar_node']:
                if Path(executable).name==name:found.setdefault(name,[]).append({'pid':int(path.parent.name),'argv':argv})
    return found


def lifecycle(command):
    # Official lifecycle manager service; no control/motion requests.
    result=subprocess.run(['ros2','service','call','/lifecycle_manager_navigation/manage_nodes',
        'nav2_msgs/srv/ManageLifecycleNodes','{command: '+str(command)+'}'],capture_output=True,text=True,timeout=50)
    if result.returncode or 'success=True' not in result.stdout:raise RuntimeError('Lifecycle manager failed: '+result.stdout[-1800:]+result.stderr[-800:])


def start_bt(argv,name):
    shell='source '+shlex.quote(str(ROOT/'agv_env.sh'))+'; exec '+shlex.join(argv)
    subprocess.run(['tmux','new-window','-d','-t','agv-nav','-n',name,'bash','-lc',shell],check=True)
    until=time.monotonic()+12
    while time.monotonic()<until:
        records=processes().get('bt_navigator',[])
        if len(records)==1:return records[0]['pid']
        if len(records)>1:raise RuntimeError('Duplicate BT detected; stop deployment and inspect.')
        time.sleep(.2)
    raise RuntimeError('New BT process did not appear')


def terminate_bt(pid):
    os.kill(pid,signal.SIGTERM)
    until=time.monotonic()+10
    while Path('/proc',str(pid)).exists() and time.monotonic()<until:time.sleep(.1)
    if Path('/proc',str(pid)).exists():raise RuntimeError('Old BT still running; refusing duplicate process.')


def choose_reload(current,original,journal,rollback):
    bt=current.get('bt_navigator',[])
    if len(bt)>1 or not rollback and len(bt)!=1:raise RuntimeError('Need exactly one BT process; partial deployment needs rollback.')
    if rollback:
        old=original.get('bt_navigator',[])
        if len(old)!=1:raise RuntimeError('Original BT args unavailable; refusing guessed rollback.')
        if bt and bt[0]['pid'] not in (old[0]['pid'],journal.get('new_bt_pid')):
            raise RuntimeError('Untracked BT process; refusing to terminate it.')
        return old[0]['argv'],bt[0]['pid'] if bt else None
    return bt[0]['argv']+['-r','goal_pose:=/navigation/disabled_direct_goal'],bt[0]['pid']


def normalize_nodes(query,transition):
    for name in reversed(NAV):
        state=query(name)
        if state is None and name=='bt_navigator':continue
        if state=='active':transition(name,'deactivate');state='inactive'
        if state=='inactive':transition(name,'cleanup');state='unconfigured'
        if state!='unconfigured':raise RuntimeError('Cannot safely normalize '+name+': '+str(state))


def node_state(name):
    r=subprocess.run(['ros2','lifecycle','get','/'+name],capture_output=True,text=True,timeout=8)
    if r.returncode or 'Node not found' in r.stdout:return None
    return r.stdout.strip().split()[0] if r.stdout.strip() else None


def node_transition(name,action):
    r=subprocess.run(['ros2','lifecycle','set','/'+name,action],capture_output=True,text=True,timeout=15)
    if r.returncode or 'Transitioning successful' not in r.stdout:raise RuntimeError('Lifecycle '+name+' '+action+' failed: '+r.stdout[-800:])


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');parser.add_argument('--rollback',action='store_true');a=parser.parse_args()
    s=get('status');c=get('control/state');check_safe(s,c)
    before=processes();marker='goal_pose:=/navigation/disabled_direct_goal'
    original_file=OUT/'runtime_before_isolation.json';journal_file=OUT/'reload_journal.json'
    journal=json.loads(journal_file.read_text()) if journal_file.exists() else {}
    original=json.loads(original_file.read_text()) if original_file.exists() else before
    replacement,oldpid=choose_reload(before,original,journal,a.rollback)
    print(json.dumps({'safe':True,'bt_pid':oldpid,'will_reset_navigation_group':NAV,
        'protected':{k:[x['pid'] for x in v] for k,v in before.items() if k!='bt_navigator'}},indent=2))
    if not a.apply:return
    OUT.mkdir(exist_ok=True)
    if not a.rollback and oldpid and marker in before['bt_navigator'][0]['argv']:
        if journal.get('stage')=='VERIFIED':print('Already isolated; no duplicate reload.');return
        raise RuntimeError('Incomplete isolation journal; inspect or use --apply --rollback.')
    if not a.rollback:
        if original_file.exists() and journal.get('stage') not in (None,'ROLLED_BACK'):
            raise RuntimeError('Preserved transaction exists; do not overwrite recovery args.')
        original_file.write_text(json.dumps(before,indent=2));original=before
        journal={'stage':'PREPARED','old_bt_pid':oldpid,'new_bt_pid':None}
    def stage(value,**extra):
        journal.update(stage=value,at_unix=time.time(),**extra)
        temp=journal_file.with_suffix('.tmp');temp.write_text(json.dumps(journal,indent=2));temp.replace(journal_file)
    check_safe(get('status'),get('control/state'))
    if a.rollback:
        # RESET disconnects manager bonds. In partially transitioned states it
        # may refuse; inspect each actual navigation lifecycle state afterwards.
        try:lifecycle(3)
        except RuntimeError:pass
        normalize_nodes(node_state,node_transition)
        stage('ROLLBACK_RESET')
    else:
        lifecycle(3);stage('RESET_DONE')
    if oldpid is not None:terminate_bt(oldpid)
    stage('OLD_EXITED')
    newpid=start_bt(replacement,'bt_guarded' if not a.rollback else 'bt_rollback')
    stage('NEW_STARTED',new_bt_pid=newpid)
    time.sleep(2);stage('STARTUP_ATTEMPTED')
    lifecycle(0);stage('ACTIVE')
    after=processes()
    for key in original:
        if key!='bt_navigator' and original[key]!=after.get(key):raise RuntimeError('Protected process changed: '+key)
    print('BT replaced:',newpid,'; protected processes unchanged')
    check_safe(get('status'),get('control/state'))
    subprocess.run(['sudo','-n','systemctl','restart','agv-mobile-api.service'],check=True,timeout=20)
    stage('API_RESTARTED')
    until=time.monotonic()+25
    while time.monotonic()<until:
        try:
            s=get('status')
            if s.get('navigation_ready') and s.get('localization_state')=='LOCALIZED' and all(s.get('lifecycle_states',{}).get(n)=='active' for n in NAV):break
        except Exception:pass
        time.sleep(.3)
    else:raise RuntimeError('API/Nav2 readiness not confirmed; inspect journal, do not ARM.')
    (OUT/'runtime_after_isolation.json').write_text(json.dumps({'status':s,'processes':after},indent=2))
    stage('ROLLED_BACK' if a.rollback else 'VERIFIED')
    print('PASS: Nav2 READY/LOCALIZED; no ARM/Goal issued. Verify /goal_pose graph before operator use.')


if __name__=='__main__':
    try:main()
    except Exception as error:raise SystemExit(str(error)+'; journal: '+str(OUT/'reload_journal.json'))
