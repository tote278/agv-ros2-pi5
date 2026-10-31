"""Load entire API module/imports except automatic global app; inject hardware fixtures.
No module global app, Runtime.__init__/start, TCP service, ROS or production POST.
"""
import ast,asyncio,copy,hashlib,json,math,os,secrets,sys,threading,time,types
from pathlib import Path
from contextlib import asynccontextmanager
from functools import wraps
from typing import Any,Callable,Literal
from fastapi import FastAPI,Header,HTTPException,Request,WebSocket,WebSocketDisconnect
from fastapi.responses import FileResponse,Response,JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field,field_validator
from test_integration import Runtime as HardwareFixture

sys.dont_write_bytecode=True
S=Path(__file__).parents[1];REPORT=S.parent
sys.path.insert(0,str(REPORT/'baseline/mobile_app/backend'))

class RuntimeFixture(HardwareFixture):
    def __init__(self):
        super().__init__();self.config={'realtime':{'rate_hz':10},'maps':{'root':'/tmp/totet-never-used-map-library'}}
        self.auth=types.SimpleNamespace(valid=lambda t:t=='TEST_PIN_TOKEN',session_status=lambda t:{'valid':t=='TEST_PIN_TOKEN'})
        self.control_connections={};self.arm_owner=None;self.arm_connection=None;self.motion_enabled=False;self.losses=[]
        self.events.snapshot=lambda limit:[];self.web_last_release={}
        self.state.update(ros_ready=True,mock=False,mode='NAVIGATION',map_loaded=True,lifecycle_states={'amcl':'active','map_server':'active'},health={},control={})
        self.state['selected_map']['valid']=True
        self.ensure_saved_map=lambda:None;self.bridge.rviz_goal_gated=lambda:True;self.bridge.initial_pose_input_safe=lambda:True
        self.cancel_sequence=lambda:None;self.arbiter.stopped=lambda reason:None
        self.bridge.stop=lambda:{'state':'STOPPED','confirmed':True,'fixture':True}
        self.bridge.cancel=lambda:(True,'Fixture cancel')
        self.arm_gate=lambda:{'ready':True,'checks':[],'reasons':[]}
        self.localization_gate=lambda *a:{'ready':True,'reasons':[]}
        self.invalidate_for_relocalization=lambda:setattr(self,'command_epoch',self.command_epoch+1)
        self.poses=[];self.bridge.set_initial_pose=lambda x,y,yaw:(self.poses.append((x,y,yaw)) or True)
        self.map_cache.snapshot=lambda:({'revision':1,'width':2,'height':2,'resolution':.1},b'OFFLINE_IMAGE_BYTES')
    def authenticate_socket(self,ident,token):
        if not self.auth.valid(token):return False
        self.control_connections[ident]={'token':token,'ping':time.monotonic()};return True
    def connection_lost(self,ident):self.losses.append(ident);self.control_connections.pop(ident,None);return False
    def transport_lost(self):raise AssertionError('Read-only observer must not revoke fixture authority')
    def realtime(self,include_slow=None):return {'type':'telemetry','backend_id':self.backend_id,'server_time_ms':time.time()*1000,'status':copy.deepcopy(self.state),'visual':{'scan':{'points':[[1,0]]},'global_costmap':{'points':[[0,0]]}}}
    def control_conditions(self,*a):return []
    def source_selection_gate(self,*a):return {'ready':False,'grants_motion':False}
    def start(self):raise AssertionError('Runtime.start is forbidden')
    def stop(self):raise AssertionError('Runtime.stop is forbidden')


def factory(path,flag,assets=None):
    path=Path(path);tree=ast.parse(path.read_text());module=types.ModuleType('offline_factory_'+secrets.token_hex(8));ns=module.__dict__;sys.modules[module.__name__]=module
    # Load entire module/imports/classes, omitting ONLY automatic global app creation.
    # Never instantiate the real Runtime (private keys, battery, ROS) during tests.
    root=REPORT.parents[1]
    for dependency in [root/'tools',root/'src/pi_esp32_bridge',root/'src/totet_command_arbiter']:
        sys.path.append(str(dependency))
    ns['__file__']=str(path)
    nodes=[copy.deepcopy(n) for n in tree.body if not (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='app' for t in n.targets))]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),ns)
    r=RuntimeFixture();original=ns['Runtime']
    r.relocalization_stationary=types.MethodType(original.relocalization_stationary,r);r.mux['available']=True
    ns['Runtime']=lambda *a:r
    if assets:ns['CONTROL_ROOT']=Path(assets)
    if not Path(ns['WEB_ROOT']).exists():ns['WEB_ROOT']=root/'mobile_app/web_map'
    previous=os.environ.get('AGV_ENABLE_STAGED_MISSIONS');os.environ['AGV_ENABLE_STAGED_MISSIONS']=str(flag)
    try:app=ns['create_app'](mock=False,start_runtime=False)
    finally:
        if previous is None:os.environ.pop('AGV_ENABLE_STAGED_MISSIONS',None)
        else:os.environ['AGV_ENABLE_STAGED_MISSIONS']=previous
    return app,r
