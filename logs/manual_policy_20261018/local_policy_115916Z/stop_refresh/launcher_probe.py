import sys,json,time
from pathlib import Path
root=Path('/home/nhomtote/robot_ws');sys.path.insert(0,str(root/'tools'));sys.path.insert(0,str(root/'mobile_app/backend'))
import command_mux_client as c
orig=c.LocalKeyboardClient.request
seen=[]
def log(self,action):
    r=orig(self,action)
    v={k:r.get(k) for k in ('grant_phase','grant_error','armed','released')}
    if not seen or seen[-1]!=v:
        seen.append(v);print('\nZERO PROBE',json.dumps(v),flush=True)
        (root/'logs/manual_policy_20261018/local_policy_115916Z/stop_refresh/launcher_phase.json').write_text(json.dumps(seen,indent=2))
    return r
c.LocalKeyboardClient.request=log
original_tick=c.LocalKeyboardClient.tick
prepared_at=None
first_ready=None
def tick(self):
    global prepared_at,first_ready
    result=original_tick(self)
    if first_ready is None and result.get('grant_phase')=='READY':first_ready=time.monotonic()
    if prepared_at is None and first_ready and time.monotonic()-first_ready>6.2:
        prepared_at=time.monotonic();print('ZERO PROBE: STOP-only prepare, no ARM',flush=True)
        return self.request('prepare')
    return result
c.LocalKeyboardClient.tick=tick
import safe_keyboard_teleop
safe_keyboard_teleop.main()
