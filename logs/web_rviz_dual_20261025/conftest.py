"""Import candidate only; restore read-only resource roots. Never start runtime."""
import sys,importlib.util,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];C=Path(__file__).parent/os.getenv('TOTET_TEST_TREE','candidate')/'mobile_app/backend'
(C.parent/'web_map').mkdir(exist_ok=True)
sys.path[:0]=[str(C),str(ROOT/'mobile_app/backend'),str(ROOT/'tools'),str(ROOT/'src/pi_esp32_bridge')]
for name in ['mit_sessions','rviz_goal_proposals','agv_mobile_api']:
 spec=importlib.util.spec_from_file_location(name,C/(name+'.py'));m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m)
 if name=='agv_mobile_api':
  m.WORKSPACE=ROOT;m.MOBILE_ROOT=ROOT/'mobile_app';m.WEB_ROOT=m.MOBILE_ROOT/'web_map';m.CONTROL_ROOT=m.MOBILE_ROOT/'web_control';m.CONTROL_CONFIG_PATH=m.MOBILE_ROOT/'config/control_center.yaml';m.MAP_SELECTION_FILE=ROOT/'config/final_map_path.txt';m.BATTERY_PROVIDER_PATH=ROOT/'src/pi_esp32_bridge/tools/battery_provider.py';m.BATTERY_CONFIG_PATH=ROOT/'src/pi_esp32_bridge/config/oled_battery.yaml'

import pytest
@pytest.fixture(autouse=True)
def no_live_shell_in_tests(monkeypatch):
 import agv_mobile_api as api
 original=api.subprocess.run
 def guarded(args,*a,**kw):
  raw=' '.join(map(str,args)) if isinstance(args,(list,tuple)) else str(args)
  if any(x in raw for x in ('agv_stop.sh','goal_ready.sh','nav_preflight.sh','agv_env.sh')):
   raise AssertionError('Test isolation: production ROS shell is forbidden: '+raw)
  return original(args,*a,**kw)
 monkeypatch.setattr(api.subprocess,'run',guarded)
