"""MIT Web-component connections in the existing API connection registry.

No ROS node, publisher, signer or alternative motion policy. PIN authentication
and all existing source/ARM/Bridge gates remain authoritative.
"""
import secrets
import time
from typing import Literal
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field


class ConnectionRequest(BaseModel):
    action: Literal['open','ping','close']
    client_id: str = Field(default='mit-app', min_length=1,max_length=64)
    connection_id: str | None = Field(default=None,max_length=64)
    sequence: int = Field(default=0,ge=0)


def expire_http_connections(runtime):
    with runtime.command_lock:
        for ident,link in list(runtime.control_connections.items()):
            if link.get('kind')=='HTTP_APP' and (not runtime.auth.valid(link['token']) or not runtime.connection_live(link)):
                runtime.connection_lost(ident)


def validate_http_motion(runtime, request, token):
    """Reject late/reordered motion after release, STOP or a previous connection."""
    links=[(i,c) for i,c in runtime.control_connections.items()
           if c.get('token')==token and c.get('kind')=='HTTP_APP']
    if not links and request.connection_id is None:
        return  # existing browser/LOCAL_KEYBOARD path, unchanged
    if (len(links)!=1 or links[0][0]!=request.connection_id
            or not runtime.auth.valid(token) or not runtime.connection_live(links[0][1])):
        raise HTTPException(409,detail={'code':'APP_CONNECTION_INVALID'})
    link=links[0][1]
    if request.command_epoch!=runtime.command_epoch:
        raise HTTPException(409,detail={'code':'STALE_COMMAND_EPOCH'})
    if request.sequence is None or request.sequence<=link['motion_sequence']:
        raise HTTPException(409,detail={'code':'STALE_MOTION_SEQUENCE'})
    link['motion_sequence']=request.sequence


def attach(app,runtime):
    @app.post('/api/v1/control/connection')
    def connection(request:ConnectionRequest,x_agv_token:str|None=Header(default=None)):
        if not runtime.auth.valid(x_agv_token):
            raise HTTPException(401,detail={'code':'AUTH_REQUIRED'})
        with runtime.command_lock:
            if request.action=='open':
                expire_http_connections(runtime)
                if any(c.get('token')==x_agv_token for c in runtime.control_connections.values()):
                    raise HTTPException(409,detail={'code':'CONNECTION_ALREADY_OPEN'})
                if len(runtime.control_connections)>=64:
                    raise HTTPException(429,detail={'code':'CONNECTION_LIMIT'})
                ident=secrets.token_hex(16)
                runtime.control_connections[ident]={'token':x_agv_token,'ping':time.monotonic(),
                    'kind':'HTTP_APP','client_id':request.client_id,'sequence':0,'motion_sequence':-1}
            else:
                ident=request.connection_id;link=runtime.control_connections.get(ident,{})
                if link.get('kind')!='HTTP_APP' or link.get('token')!=x_agv_token:
                    raise HTTPException(403,detail={'code':'CONNECTION_NOT_OWNED'})
                if not runtime.connection_live(link):
                    runtime.connection_lost(ident)
                    raise HTTPException(409,detail={'code':'CONNECTION_EXPIRED'})
                if request.sequence<=link['sequence']:
                    raise HTTPException(409,detail={'code':'STALE_CONNECTION_SEQUENCE'})
                link['sequence']=request.sequence
                if request.action=='close':runtime.connection_lost(ident)
                else:link['ping']=time.monotonic()
            return {'ok':True,'connection_id':ident,'command_epoch':runtime.command_epoch,
                    'source_owner_self':runtime.source_owner==x_agv_token,
                    'grants_motion':False,'heartbeat_timeout_ms':500}


class AppLogin(BaseModel):
    username: str = Field(min_length=1,max_length=128)
    password: str = Field(min_length=1,max_length=256)


def attach_coursework(app):
    # Separate classroom UI login. NEVER grants PIN session, source or ARM.
    import hashlib,hmac,json,os,stat,threading
    from collections import deque
    from pathlib import Path
    attempts=deque(maxlen=12);lock=threading.Lock()
    @app.post('/api/v1/app/login')
    def login(request:AppLogin):
        now=time.monotonic()
        with lock:
            while attempts and now-attempts[0]>60:attempts.popleft()
            if len(attempts)>=12:raise HTTPException(429,detail={'code':'LOGIN_RATE_LIMIT'})
            attempts.append(now)
        path=Path(os.environ.get('TOTET_COURSEWORK_CONFIG',str(Path.home()/'.config/totet/coursework_login.json')))
        try:
            mode=path.stat()
            if mode.st_uid!=os.geteuid() or stat.S_IMODE(mode.st_mode)!=0o600:raise ValueError('permissions')
            config=json.loads(path.read_text())
            iterations=config['iterations']
            if not isinstance(iterations,int) or not 210000<=iterations<=1000000:raise ValueError('cost')
            salt=bytes.fromhex(config['salt'])
            if len(salt)<16:raise ValueError('salt')
            digest=hashlib.pbkdf2_hmac('sha256',request.password.encode(),salt,iterations).hex()
        except (OSError,ValueError,KeyError,TypeError):
            raise HTTPException(503,detail={'code':'COURSEWORK_NOT_CONFIGURED'})
        if not (hmac.compare_digest(digest,config['hash']) and hmac.compare_digest(request.username.encode(),config['username'].encode())):
            raise HTTPException(401,detail={'code':'APP_LOGIN_REJECTED'})
        return {'ok':True,'flavor':'COURSEWORK_PRIVATE','grants_motion':False,'requires_pi_pin':True}
