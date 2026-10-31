#!/usr/bin/env python3
"""Review a bounded stationary ROS window; default is OFFLINE JSON only.

--observe ONLY subscribes and calls /ultrasonic/status on an existing Bridge.
It never opens serial, starts/kills a Bridge, publishes commands or calls ACK.
Explicit motor-OFF confirmation/approval and ROS_DOMAIN_ID=7 are required.
Result is reviewable evidence, never a commissioning/motion grant. The human
must verify physical truth, current serial owner and matching log epoch.
"""
import argparse
import json
import math
import os
from pathlib import Path
import time

from ultrasonic_commissioning_check import load_json
from uart_startup_guard import HealthWindow, port_owners


def finite(value):
    try:
        return type(value) in (int,float) and math.isfinite(value)
    except OverflowError:
        return False


def assess(document):
    reasons=[]
    def need(condition, text):
        if not condition:reasons.append(text)
    try:
        d=document
        need(type(d['schema_version']) is int and d['schema_version']==1
             and d['provenance']=='LIVE_READONLY_ROS','Recording schema/provenance missing')
        operator=d['operator']
        need(operator['motor_power_off_confirmed'] is True and isinstance(operator['approval_id'],str)
             and 0<len(operator['approval_id'].strip())<=128,'Operator motor-OFF/startup approval missing')
        port=d['port'];owners=port['owners']
        need(port['path']=='/dev/ttyUSB0' and port['by_id']=='usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0',
             'Wrong/unverified ESP32 USB identity')
        need(len(owners)==1 and type(owners[0]['pid']) is int and owners[0]['pid']>0
             and owners[0]['cmd_vel_usb_process'] is True,'Exactly one existing Bridge serial owner required')
        pubs=d['publishers']
        for topic in ('/odom','/imu/data_raw'):
            need(pubs[topic]==['cmd_vel_usb'],topic+': wrong/duplicate owner')
        need('cmd_vel_usb' not in pubs['/tf'],'Bridge TF must be disabled')
        for frame,node in (('odom->base_link','ekf_filter_node'),('map->odom','slam_toolbox')):
            entries=d['tf_frames'][frame]
            need(len(entries)==1 and entries[0].startswith(node+'@'),frame+': wrong/duplicate frame writer')
        now=d['now_mono'];need(finite(now) and now>=0,'Invalid capture clock')
        health=HealthWindow()
        for key in ('odom','imu'):
            rows=d['samples'][key];need(16<=len(rows)<=100,key+': insufficient/bounded sample window')
            for received,stamp in rows:
                need(finite(received) and finite(stamp) and 0<=now-received<=15,key+': bad sample time')
                health.sample(key,stamp,True,received)
        health.values=d['values']
        reasons.extend(health.evaluate(now,pubs)['reasons'])
        need(d.get('sample_fault') is None,'Invalid sample observed: '+str(d.get('sample_fault'))[:120])
        need(type(d['nonzero_cmd_count']) is int and d['nonzero_cmd_count']==0,'Nonzero command observed/unknown')
        logs=d['log_review']
        need(logs['current_owner_confirmed'] is True,'Log must belong to current owner/epoch')
        for key in ('encoder_discontinuities','too_long','invalid_r1','io_errors'):
            need(type(logs[key]) is int and logs[key]==0,'Current log fault: '+key)
        records=d['status_records'];need(3<=len(records)<=120,'Need >=3 new status records')
        previous=None;relative_lag=0.
        for row in records:
            at=row['received_mono'];s=row['status'];uart=s['uart']
            need(finite(at) and 0<=now-at<=15,'Invalid bounded status recording')
            need(uart['command_protocol']=='R1' and type(uart['esp32_error_count']) is int
                 and uart['esp32_error_count']==0 and uart['stop_confirmation_pending'] is False,
                 'R1 patch/STOP ACK/error-free transaction not established')
            need(s['hardware_verified'] is False and s['blocked'] is True and s['latched'] is True
                 and s['measurement_age_verified'] is True,'Guard must remain uncommissioned/fresh/latched')
            seq,uptime=s['measurement_sequence'],s['esp32_uptime_ms']
            if not (type(seq) is int and 0<=seq<=65535 and type(uptime) is int and 0<=uptime<=0xffffffff):
                raise ValueError('Invalid UST identity')
            if previous is not None:
                old_at,old_seq,old_up=previous
                need(at>old_at and 0<(seq-old_seq)&0xffff<0x8000
                     and 0<(uptime-old_up)&0xffffffff<0x80000000,'UST duplicate/reorder/reboot')
                relative_lag=max(0.,relative_lag+at-old_at-((uptime-old_up)&0xffffffff)/1000.)
            previous=(at,seq,uptime)
            for name in ('left','center','right'):
                c=s['channels'][name];age=c['age_sec'];distance=c['distance_m']
                need(c['source_state']==c['state']=='VALID' and finite(distance) and .22<=distance<=4.2875
                     and finite(age) and 0<=age and age+relative_lag<=.5,
                     name+': not fresh/clear for stationary review')
        if records:
            last=records[-1]
            for name in ('left','center','right'):
                need(last['status']['channels'][name]['age_sec']+relative_lag+now-last['received_mono']<=.5,
                     name+': latest measurement expired before final review')
    except (KeyError,TypeError,ValueError,OverflowError,AttributeError,IndexError) as error:
        reasons.append('Malformed/incomplete recording: '+str(error)[:100])
    return {'state':'NO_GO' if reasons else 'STATIONARY_EVIDENCE_REVIEWABLE',
            'reasons':list(dict.fromkeys(reasons)),
            'grants':{'hardware_verified':False,'arm':False,'motion':False},
            'limitations':'Declared physical power/log epoch need manual verification. No real motion or commissioning approval.'}


def observe(seconds, approval_id, motor_off, bridge_log, log_owner_pid):
    """Permission-gated reader, prepared but not executed during offline work."""
    if not motor_off or not approval_id or os.environ.get('ROS_DOMAIN_ID')!='7' or not 2<=seconds<=15:
        raise ValueError('Requires explicit approval/motor-OFF, domain7 and 2..15s duration')
    # Imports here ensure offline JSON review does not initialize any ROS node.
    from std_srvs.srv import Trigger
    from tf2_msgs.msg import TFMessage
    from rclpy.qos import qos_profile_sensor_data
    from uart_startup_guard import RosMonitor
    monitor=RosMonitor();node=monitor.node;client=node.create_client(Trigger,'/ultrasonic/status')
    frames={};records=[];pending=None;next_rpc=0.
    def tf_callback(message,info):
        gid=bytes(info.publisher_gid).hex()
        endpoints=node.get_publishers_info_by_topic('/tf')
        owner=next((p.node_name for p in endpoints if bytes(p.endpoint_gid).hex()==gid),'UNKNOWN')
        for transform in message.transforms:
            key=transform.header.frame_id+'->'+transform.child_frame_id
            if key in ('odom->base_link','map->odom'):
                frames.setdefault(key,set()).add(owner+'@'+gid)
    sub=node.create_subscription(TFMessage,'/tf',tf_callback,qos_profile_sensor_data)
    try:
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            monitor.ros.spin_once(node,timeout_sec=.05)
            now=time.monotonic()
            if pending is not None and pending.done():
                try:
                    response=pending.result()
                    if response.success:records.append({'received_mono':now,'status':json.loads(response.message)})
                except (ValueError,AttributeError,RuntimeError):pass
                pending=None
            if pending is None and now>=next_rpc and client.service_is_ready():
                pending=client.call_async(Trigger.Request());next_rpc=now+.2
        now=time.monotonic();owners=[]
        for pid in port_owners('/dev/ttyUSB0'):
            cmd=Path('/proc',str(pid),'cmdline').read_bytes().split(b'\0')
            owners.append({'pid':pid,'cmd_vel_usb_process':any(Path(x.decode()).name=='cmd_vel_usb' for x in cmd if x)})
        by_ids=[p.name for p in Path('/dev/serial/by-id').iterdir() if p.resolve()==Path('/dev/ttyUSB0')]
        graph={t:[p.node_name for p in node.get_publishers_info_by_topic(t)] for t in ('/odom','/imu/data_raw','/tf')}
        log_text=''
        if bridge_log:
            path=Path(bridge_log)
            if path.is_symlink() or not path.is_file() or path.stat().st_size>4*1024*1024:
                raise ValueError('Bridge log must be regular <=4MiB')
            log_text=path.read_text(errors='replace')
        logs={'current_owner_confirmed':bool(bridge_log and len(owners)==1 and log_owner_pid==owners[0]['pid']),
              'encoder_discontinuities':log_text.count('Encoder counter discontinuity'),
              'too_long':log_text.count('TOO_LONG'),'invalid_r1':log_text.count('Ignoring invalid R1'),
              'io_errors':sum(log_text.count(s) for s in ('UART read error','UART write error','Cannot open UART'))}
        return {'schema_version':1,'provenance':'LIVE_READONLY_ROS',
                'operator':{'motor_power_off_confirmed':motor_off,'approval_id':approval_id},
                'port':{'path':'/dev/ttyUSB0','by_id':by_ids[0] if len(by_ids)==1 else None,'owners':owners},
                'publishers':graph,'tf_frames':{k:sorted(v) for k,v in frames.items()},
                'now_mono':now,'samples':{k:list(v) for k,v in monitor.health.samples.items()},
                'values':monitor.health.values,'status_records':records[-120:],
                'nonzero_cmd_count':1 if (monitor.health.fault or '').startswith('Nonzero command observed') else 0,
                'sample_fault':monitor.health.fault,
                'log_review':logs}
    finally:
        node.destroy_subscription(sub);monitor.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',nargs='?');parser.add_argument('--observe',action='store_true')
    parser.add_argument('--seconds',type=float,default=5.)
    parser.add_argument('--operator-motor-off-confirmed',action='store_true')
    parser.add_argument('--operator-approval-id');parser.add_argument('--bridge-log',type=Path)
    parser.add_argument('--log-owner-pid',type=int)
    args=parser.parse_args(argv)
    try:
        if args.observe:
            recording=observe(args.seconds,args.operator_approval_id,args.operator_motor_off_confirmed,args.bridge_log,args.log_owner_pid)
            result={'recording':recording,'review':assess(recording)}
        elif args.input:result={'review':assess(load_json(Path(args.input)))}
        else:raise ValueError('Offline input required; --observe needs separate operator approval')
    except (OSError,ValueError,RuntimeError) as error:
        result={'review':{'state':'NO_GO','reasons':[str(error)[:200]]}}
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result['review']['state']=='STATIONARY_EVIDENCE_REVIEWABLE' else 2


if __name__=='__main__':raise SystemExit(main())
