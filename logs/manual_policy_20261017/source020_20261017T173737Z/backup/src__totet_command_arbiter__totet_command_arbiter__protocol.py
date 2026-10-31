"""Small signed control envelopes and latest-frame command messages (same Pi)."""
import hashlib
import hmac
import json
import os
import stat
from .core import finite, SOURCES, LEASE

INPUTS={source:'/command/input/'+source.lower() for source in SOURCES}
OWNERS={'WEB':'agv_mobile_api','KEYBOARD':'agv_safe_keyboard','NAV2':'totet_nav2_command_input'}
CONTROL='/command/control'
STOP='/command/stop'
STATUS='/command/status'
OUTPUT='/cmd_vel'


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def private_key(path):
    if not path:return None
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|getattr(os,'O_NOFOLLOW',0))
        with os.fdopen(fd,'rb') as stream:
            info=os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o077:return None
            value=stream.read(33)
            return value if len(value)==32 else None
    except (OSError,ValueError):return None


def bounded(raw):
    if not isinstance(raw,str) or len(raw.encode())>4096:return None
    def pairs(values):
        result={}
        for key,value in values:
            if key in result:raise ValueError('Duplicate key')
            result[key]=value
        return result
    try:return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
    except (ValueError,TypeError,RecursionError):return None


def identity(d,now):
    return (isinstance(d,dict) and d.get('version')==1 and type(d.get('version')) is int
            and d.get('source') in SOURCES and isinstance(d.get('lease_id'),str)
            and LEASE.fullmatch(d['lease_id']) and type(d.get('sequence')) is int
            and 1<=d['sequence']<2**31 and finite(now) and finite(d.get('issued_at'))
            and -.05<=now-d['issued_at']<=.3)


def sign_control(payload,key):
    if not isinstance(key,bytes) or len(key)!=32:return None
    return canonical({'payload':payload,'signature':hmac.new(key,canonical(payload),hashlib.sha256).hexdigest()}).decode()


def decode_control(raw,key,now):
    if not isinstance(key,bytes) or len(key)!=32:return None
    value=bounded(raw)
    try:
        if not isinstance(value,dict) or set(value)!={'payload','signature'}:return None
        d=value['payload'];signature=value['signature']
        if not isinstance(signature,str) or not hmac.compare_digest(signature,hmac.new(key,canonical(d),hashlib.sha256).hexdigest()):return None
        if not identity(d,now) or set(d)!={'version','action','source','lease_id','sequence','issued_at','armed','context','generation'}:return None
        if d['action'] not in ('select','renew') or type(d['armed']) is not bool or not isinstance(d['context'],dict):return None
        if not isinstance(d['generation'],str) or not LEASE.fullmatch(d['generation']):return None
        return d
    except (ValueError,TypeError,KeyError,RecursionError):return None


def decode_input(raw,now):
    d=bounded(raw)
    if not identity(d,now) or set(d)!={'version','source','lease_id','sequence','issued_at','linear','angular'}:return None
    if now-d['issued_at']>.25 or not finite(d['linear']) or not finite(d['angular']):return None
    if not -.08<=d['linear']<=.10 or abs(d['angular'])>.30:return None
    return d


def input_message(source,lease_id,sequence,linear,angular,now):
    return canonical({'version':1,'source':source,'lease_id':lease_id,'sequence':sequence,
                      'issued_at':now,'linear':float(linear),'angular':float(angular)}).decode()


def graph_errors(publishers,subscribers,source=None):
    errors=[]
    if publishers.get(OUTPUT)!=['totet_command_arbiter']:errors.append('Output must have exactly one arbiter publisher')
    if subscribers.get(OUTPUT,[]).count('cmd_vel_usb')!=1:errors.append('Output requires one Bridge subscriber')
    if source and publishers.get(INPUTS[source])!=[OWNERS[source]]:errors.append('Selected input has wrong/duplicate publisher')
    if publishers.get(CONTROL)!=['agv_mobile_api']:errors.append('Control authority publisher missing/duplicate')
    return errors
