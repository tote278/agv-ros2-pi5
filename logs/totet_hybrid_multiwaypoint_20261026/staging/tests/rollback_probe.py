"""Child process probe for clean-copy API factory; no TCP/ROS/startup."""
import json,sys
from pathlib import Path
from fastapi.testclient import TestClient
from compat_factory import factory
candidate=Path(sys.argv[1]);flag=int(sys.argv[2]);expected=sys.argv[3]=='supported'
for name in ['mission_api','mission_core','rviz_goal_proposals','mit_sessions','web_maps']:sys.modules.pop(name,None)
sys.path.insert(0,str(candidate/'mobile_app/backend'))
app,r=factory(candidate/'mobile_app/backend/agv_mobile_api.py',flag);c=TestClient(app);headers={'X-AGV-Token':'TEST_PIN_TOKEN'}
try:
    health=c.get('/api/v1/health');assert health.status_code==200
    assert bool(health.json().get('features',{}).get('multi_waypoint',{}).get('supported',False))==expected
    assert c.get('/api/v1/nav/mission',headers=headers).status_code==(200 if expected else 404)
    assert c.get('/control').status_code==200
    assert c.get('/control-assets/app.js').content==(candidate/'mobile_app/web_control/app.js').read_bytes()
    r.previews['single']={'points':[{'x':1.,'y':0.,'yaw_deg':0.,'wait_sec':0.}]}
    goal=c.post('/api/v1/nav/goal',headers=headers,json={'x':1,'y':0,'yaw_deg':0,'confirmed':True,'preview_id':'single'})
    assert goal.status_code==202 and len(r.sends)==1
    assert c.post('/api/v1/nav/cancel').status_code==200
    r.web_manual=None
    assert c.post('/api/v1/stop').status_code==200
    print(json.dumps({'pass':True,'flag':flag,'supported':expected,'factory_source':str(candidate/'mobile_app/backend/agv_mobile_api.py'),'single_goal_fixture':True,'cancel_stop_fixture':True,'runtime_start_called':False,'production_requests':0}))
finally:
    if getattr(r,'mission_pulse',None):r.mission_pulse.close()
