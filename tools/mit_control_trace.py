#!/usr/bin/env python3
"""Passive MIT/API/DDS capture. No token, POST, ARM, serial, or command publisher.

DDS input receipt here is observer-side, NOT proof of MUX ingest acceptance.
Exact receive/accept timestamps require instrumentation inside the MUX process.
"""
import argparse
import datetime
import json
from pathlib import Path
import subprocess
import threading
import time
import urllib.request
import urllib.parse

MUX_FIELDS = ('phase','active_source','requested_source','lease_id','armed','reason',
              'generation','last_output','healthy','issued_at','available','invalid_messages')
INPUT_FIELDS = ('source','lease_id','sequence','issued_at','linear','angular')
TX_FIELDS = ('last_stop_sent_mono','last_stop_ack_mono','manual_start_ready','stationary_verified','motion_zero_pending')
EVENT_FIELDS = ('at_mono','event','phase','connection_id','command_epoch','reason','source',
                'from_phase','pin_valid','armed','lease_id','mux_phase','mux_reason','mux_generation',
                'heartbeat_age_sec','idle_age_sec','ttl_remaining_sec','stop_sent_mono','stop_ack_mono',
                'ack_age_sec','stop_pending','output','service_reason','active_source','context_matches',
                'profile','expires_mono','activity_mono')

def pick(data, fields):
    return {k:data[k] for k in fields if k in data} if isinstance(data,dict) else {}


def message_gid(info):
    # Jazzy here supplies a dict with timestamps but no publisher_gid. Other
    # rclpy versions supply MessageInfo objects. Missing identity stays unknown.
    value=info.get('publisher_gid') if isinstance(info,dict) else getattr(info,'publisher_gid',None)
    if value is None:return None
    try:return bytes(value).hex()
    except (TypeError,ValueError):return None


def status_view(s):
    c=s.get('control') or {};robot=s.get('robot_safety') or {};rs=robot.get('status') or {}
    return {'ros_ready':s.get('ros_ready'),'mock':s.get('mock'),'backend_id':s.get('backend_id'),
            'armed':c.get('armed'),'command_epoch':c.get('command_epoch'),
            'mux':pick(c.get('command_mux'),MUX_FIELDS),'safety_fresh':robot.get('fresh'),
            'context':pick(rs.get('context'),('epoch_nonce','connection_epoch_nonce')),
            'stop':pick(rs.get('stop_transaction'),TX_FIELDS),
            'uart':pick(rs.get('uart'),('command_protocol','stop_confirmation_pending','command_sequence','command_epoch')),
            'grant':pick(rs.get('manual_approval'),('authorized','reason','scope','command_profile','expires_in_sec')),
            'last_motion_stop':pick((rs.get('stop_transaction') or {}).get('last_motion_stop'),('reason','at_mono')),
            'arm_failures':[x.get('code') for x in (c.get('arm_gate') or {}).get('checks',[]) if x.get('state')=='FAIL']}


def event_view(e):
    m=e.get('message','');name,_,body=m.partition(' ')
    if name in ('WEB_HANDSHAKE','WEB_RELEASE','WEB_RELEASED','WEB_READY'):
        try:data=pick(json.loads(body),EVENT_FIELDS)
        except (ValueError,TypeError):return None
        return {'server_wall_s':e.get('timestamp'),'event':name,'data':data}
    if m=='ARM accepted; no goal or velocity sent':
        return {'server_wall_s':e.get('timestamp'),'event':'ARM_ACCEPTED'}
    # Other raw server messages are deliberately not dumped (may contain secrets).
    return None


class Capture:
    def __init__(self, stream):
        self.stream=stream;self.lock=threading.Lock();self.previous={};self.counts={}
    def write(self,kind,data):
        row={'kind':kind,'wall_ns':time.time_ns(),'mono_ns':time.monotonic_ns(),'data':data}
        with self.lock:
            self.stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n');self.stream.flush()
            self.counts[kind]=self.counts.get(kind,0)+1
    def input(self, raw, gid=None):
        try:d=json.loads(raw)
        except ValueError:self.write('dds_input_invalid_json',{});return
        if not isinstance(d,dict) or not isinstance(d.get('source'),str) or not isinstance(d.get('lease_id'),str):
            self.write('dds_input_invalid_schema',{});return
        now=time.monotonic_ns();source=d.get('source');key=(source,d.get('lease_id'))
        previous=self.previous.get(key);self.previous[key]=now
        self.write('dds_input_observed',{'input':pick(d,INPUT_FIELDS),'publisher_gid':gid,
            'observer_receipt_mono_ns':now,'observer_gap_ms':None if previous is None else (now-previous)/1e6,
            'mux_accepted':'UNKNOWN'})


def api_loop(capture,done,base):
    seen=set();next_events=0.
    while not done.is_set():
        start=time.monotonic()
        for route in ['/api/v1/status']+(['/api/v1/events?limit=200'] if start>=next_events else []):
            before=time.monotonic_ns()
            try:
                req=urllib.request.Request(base+route,method='GET')
                with urllib.request.urlopen(req,timeout=1) as response:d=json.load(response)
                capture.write('observer_http',{'route':route,'rtt_ms':(time.monotonic_ns()-before)/1e6,
                                               'scope':'observer GET RTT, not Android control RTT'})
                if route.endswith('/status'):capture.write('api_status',status_view(d))
                else:
                    next_events=time.monotonic()+.5
                    for e in d.get('events',[]):
                        view=event_view(e)
                        if view is not None:
                            ident=json.dumps(view,sort_keys=True)
                            if ident not in seen:seen.add(ident);capture.write('api_event',view)
            except Exception as error:capture.write('observer_http_error',{'route':route,'error_type':type(error).__name__})
        done.wait(max(0,.2-(time.monotonic()-start)))


def power_loop(capture,done):
    while not done.is_set():
        try:
            result=subprocess.run(['vcgencmd','get_throttled'],capture_output=True,text=True,timeout=1)
            text=result.stdout.strip()
            if text.startswith('throttled=0x'):capture.write('pi_throttled',{'value':text})
        except (OSError,subprocess.TimeoutExpired):pass
        done.wait(1.)


def ros_observer(capture):
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import QoSProfile,ReliabilityPolicy
    from std_msgs.msg import String,Bool
    from geometry_msgs.msg import Twist
    from rcl_interfaces.msg import Log
    rclpy.init(args=[])
    node=Node('totet_mit_passive_trace',enable_rosout=False,start_parameter_services=False)
    qos=QoSProfile(depth=100,reliability=ReliabilityPolicy.BEST_EFFORT)
    def input_cb(msg,info):capture.input(msg.data,message_gid(info))
    def status_cb(msg):
        try:capture.write('mux_status_observed',pick(json.loads(msg.data),MUX_FIELDS))
        except ValueError:capture.write('mux_status_invalid_json',{})
    def stop_cb(msg,info):capture.write('priority_stop_observed',{'stop':msg.data,'publisher_gid':message_gid(info)})
    def output_cb(msg):capture.write('mux_output_observed',{'linear':msg.linear.x,'angular':msg.angular.z})
    def log_cb(msg):
        if msg.name=='totet_command_arbiter' and msg.msg.startswith('MUX_INPUT_REVOKE '):
            try:capture.write('mux_internal_revoke',json.loads(msg.msg.split(' ',1)[1]))
            except ValueError:pass
        elif msg.name=='cmd_vel_usb':
            for marker in ('Command timeout','UART write error','UART read error','MCU_STOP_DURING_MOTION','MCU_START_ZERO_HANDSHAKE_TIMEOUT'):
                if marker in msg.msg:
                    capture.write('bridge_log',{'marker':marker,'ros_stamp_sec':msg.stamp.sec,'ros_stamp_nanosec':msg.stamp.nanosec});break
    node.create_subscription(String,'/command/input/web',input_cb,qos)
    node.create_subscription(String,'/command/status',status_cb,qos)
    node.create_subscription(Bool,'/command/stop',stop_cb,qos)
    node.create_subscription(Twist,'/cmd_vel',output_cb,qos)
    node.create_subscription(Log,'/rosout',log_cb,qos)
    return rclpy,node


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seconds',type=float,default=120);p.add_argument('--ros',action='store_true')
    p.add_argument('--api',default='http://127.0.0.1:8765');p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if not 1<=a.seconds<=600:p.error('seconds must be 1..600')
    u=urllib.parse.urlsplit(a.api)
    if u.scheme not in ('http','https') or not u.netloc or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):
        p.error('API must be an HTTP origin without credentials/path')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x') as stream:
        c=Capture(stream);done=threading.Event();ros=node=None
        c.write('capture_start',{'read_only':True,'mux_acceptance':'UNKNOWN: observer receipt is not MUX acceptance',
            'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
            'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
        if a.ros:ros,node=ros_observer(c)
        workers=[threading.Thread(target=f,args=args,daemon=True) for f,args in
                 [(api_loop,(c,done,a.api.rstrip('/'))),(power_loop,(c,done))]]
        for w in workers:w.start()
        deadline=time.monotonic()+a.seconds
        try:
            while time.monotonic()<deadline:
                if node:ros.spin_once(node,timeout_sec=.05)
                else:done.wait(.05)
        except KeyboardInterrupt:pass
        finally:
            done.set()
            for w in workers:w.join(timeout=3)
            if node:
                for topic in ('/cmd_vel','/command/input/web','/command/control','/command/stop'):
                    c.write('graph_publishers',{'topic':topic,'publishers':[{'name':x.node_name,'namespace':x.node_namespace,'gid':bytes(x.endpoint_gid).hex()} for x in node.get_publishers_info_by_topic(topic)]})
                node.destroy_node();ros.shutdown()
            c.write('capture_end',{'counts':dict(c.counts)})
    print(a.output)

if __name__=='__main__':main()
