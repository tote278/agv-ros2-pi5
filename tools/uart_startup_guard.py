#!/usr/bin/env python3
"""Bounded startup supervisor for the existing USB Bridge, never a serial reader.

Owns one launch process group. Only ROS subscriptions are created; no publisher,
Action, initialpose, ARM, DTR/RTS toggling or firmware command is implemented here.
"""
import argparse
from collections import deque
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import time


def port_owners(port):
    result = subprocess.run(['fuser', str(port)], capture_output=True, text=True, timeout=3)
    if result.returncode not in (0, 1):
        raise RuntimeError('Cannot determine serial owners: '+result.stderr.strip())
    return sorted({int(p) for p in result.stdout.split() if p.isdigit()})


def require_free_port(port):
    owners = port_owners(port)
    if owners:
        raise RuntimeError(f'Serial port {port} already owned by PID(s) {owners}; no process killed')


def live_group_members(pgid):
    members=[]
    for entry in Path('/proc').iterdir():
        if not entry.name.isdigit():
            continue
        try:
            fields=(entry/'stat').read_text().rsplit(')',1)[1].split()
            if int(fields[2])==pgid and fields[0]!='Z':
                members.append(int(entry.name))
        except (FileNotFoundError,ProcessLookupError):
            pass
    return members


def stop_owned_process(process, emit, grace=6.0):
    """Signal ONLY our child group; do not restart until every child exited."""
    pgid = process.pid  # Popen(start_new_session=True), not a discovered foreign PID.
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            break
        emit('STOP_CHILD', pid=process.pid, signal=sig.name)
        deadline = time.monotonic()+grace
        while time.monotonic()<deadline:
            process.poll()  # Reap launch, but it may have surviving children.
            try:
                os.killpg(pgid, 0)
            except ProcessLookupError:
                process.wait(timeout=1)
                return
            time.sleep(.1)
    process.poll()
    # Zombie descendants do not own the UART; the next ownership check remains
    # mandatory even after SIGKILL. A surviving live owner prevents a retry.
    survivors=live_group_members(pgid)
    if process.poll() is None or survivors:
        raise RuntimeError(f'Owned process group {pgid} could not be stopped; live PIDs {survivors}; no retry')


class HealthWindow:
    """No ROS imports: deterministic validation also used by offline tests."""
    def __init__(self):
        self.samples = {key:deque(maxlen=100) for key in ('odom', 'imu')}
        self.values = {}
        self.fault = None

    def sample(self, key, stamp, valid, now):
        queue = self.samples[key]
        if not valid or stamp<=0 or queue and stamp<=queue[-1][1]:
            self.fault = f'{key}: invalid/non-increasing ROS sample timestamp or values'
            return
        queue.append((now, stamp))

    def evaluate(self, now, publishers):
        reasons = []
        rates = {}
        if self.fault:
            reasons.append(self.fault)
        for key, queue in self.samples.items():
            window = [(arrival,stamp) for arrival,stamp in queue if now-arrival<=2.5]
            if len(window)<16 or window[-1][0]-window[0][0]<1:
                reasons.append(key+': waiting for at least 1 s of actual samples')
                continue
            span = window[-1][1]-window[0][1]
            rate = (len(window)-1)/span if span>0 else 0
            rates[key+'_hz'] = round(rate, 3)
            if not 15<=rate<=25 or now-window[-1][0]>.5:
                reasons.append(key+': stale/unhealthy rate '+str(round(rate,3)))
        for key in ('safety', 'rpm_left', 'rpm_right', 'pwm_left', 'pwm_right'):
            value, age = self.values.get(key, (None, -math.inf))
            valid = value is True if key=='safety' else isinstance(value,(float,int)) and math.isfinite(value) and abs(value)<=.1
            if now-age>.5 or not valid:
                reasons.append(key+': STOP/zero not confirmed by fresh telemetry')
        for topic in ('/odom','/imu/data_raw'):
            owners = publishers.get(topic, [])
            if owners!=['cmd_vel_usb']:
                reasons.append(topic+': expected exactly one cmd_vel_usb publisher, got '+str(owners))
        return {'ready':not reasons, 'reasons':reasons, 'rates':rates,
                'samples':{key:len(value) for key,value in self.samples.items()}}


class RosMonitor:
    def __init__(self):
        import rclpy
        from nav_msgs.msg import Odometry
        from sensor_msgs.msg import Imu
        from geometry_msgs.msg import Twist
        from std_msgs.msg import Bool, Float32, Int32
        from rclpy.qos import qos_profile_sensor_data
        self.ros = rclpy
        rclpy.init()
        self.node = rclpy.create_node('uart_startup_health_'+str(os.getpid()))
        self.health = HealthWindow()
        self.subscriptions = []
        def stamped(key, msg):
            stamp = msg.header.stamp.sec+msg.header.stamp.nanosec/1e9
            age = self.node.get_clock().now().nanoseconds/1e9-stamp
            if key=='odom':
                p=msg.pose.pose; t=msg.twist.twist
                values=(p.position.x,p.position.y,p.orientation.z,p.orientation.w,t.linear.x,t.angular.z)
                valid=msg.header.frame_id=='odom' and msg.child_frame_id=='base_link'
            else:
                a=msg.angular_velocity; b=msg.linear_acceleration
                values=(a.x,a.y,a.z,b.x,b.y,b.z)
                valid=bool(msg.header.frame_id)
            self.health.sample(key, stamp, valid and -.2<=age<=1 and all(math.isfinite(x) for x in values),time.monotonic())
        for topic,kind,key in [('/odom',Odometry,'odom'),('/imu/data_raw',Imu,'imu')]:
            self.subscriptions.append(self.node.create_subscription(kind,topic,lambda m,k=key:stamped(k,m),qos_profile_sensor_data))
        for topic,kind,key in [('/esp32_safety',Bool,'safety'),('/wheel_rpm_left',Float32,'rpm_left'),
                              ('/wheel_rpm_right',Float32,'rpm_right'),('/motor_pwm_left',Int32,'pwm_left'),
                              ('/motor_pwm_right',Int32,'pwm_right')]:
            self.subscriptions.append(self.node.create_subscription(kind,topic,
                lambda m,k=key:self.health.values.update({k:(m.data,time.monotonic())}),qos_profile_sensor_data))
        def cmd(msg):
            if any(getattr(v,k)!=0 for v in (msg.linear,msg.angular) for k in ('x','y','z')):
                self.health.fault='Nonzero command observed during stationary UART startup'
        self.subscriptions.append(self.node.create_subscription(Twist,'/cmd_vel',cmd,qos_profile_sensor_data))

    def wait(self, process, timeout):
        deadline=time.monotonic()+timeout
        result={'ready':False,'reasons':['No ROS samples yet']}
        while time.monotonic()<deadline:
            if process.poll() is not None:
                result['reasons']=['Bridge launch exited: '+str(process.returncode)]
                break
            self.ros.spin_once(self.node,timeout_sec=.1)
            publishers={topic:[p.node_name for p in self.node.get_publishers_info_by_topic(topic)]
                        for topic in ('/odom','/imu/data_raw')}
            result=self.health.evaluate(time.monotonic(),publishers)
            if self.health.fault:
                result['fatal']=True
                break
            if result['ready']:
                break
        return result

    def close(self):
        self.node.destroy_node()
        self.ros.shutdown()


def uart_log_evidence(path):
    """Bounded log tail, not another reader of the serial device."""
    with path.open('rb') as f:
        size=f.seek(0,os.SEEK_END)
        f.seek(max(0,size-8192))
        text=f.read(8192).decode('utf-8',errors='replace')
    return {'tail_bytes':min(size,8192),
            'unterminated_input_mentions':text.count('Discarding oversized unterminated UART input'),
            'invalid_r1_mentions':text.count('Ignoring invalid R1 frame'),
            'invalid_telemetry_mentions':text.count('Ignoring invalid telemetry'),
            'open_error_mentions':text.count('Cannot open UART'),
            'io_error_mentions':text.count('UART read error')+text.count('UART write error')}


def startup(port, directory, ready_file, attempts=3, timeout=18, *, monitor_factory=RosMonitor,
            launcher=subprocess.Popen, free_port=require_free_port, stop=stop_owned_process):
    directory.mkdir(parents=True,exist_ok=True)
    def emit(event, **fields):
        value={'utc':datetime.now(timezone.utc).isoformat(),'monotonic':time.monotonic(),'event':event,**fields}
        with (directory/'recovery.jsonl').open('a') as f:
            f.write(json.dumps(value,ensure_ascii=False)+'\n')
        print('[UART STARTUP] '+json.dumps(value,ensure_ascii=False),flush=True)
    def publish_result(value):
        temporary=ready_file.with_suffix('.tmp')
        temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2))
        temporary.replace(ready_file)
    process = None
    monitor = None
    output = None
    try:
        for attempt in range(1,attempts+1):
            free_port(port)  # Never kill an owner not started by this supervisor.
            monitor=monitor_factory()
            output=(directory/f'attempt_{attempt}.log').open('w')
            command=['ros2','launch','pi_esp32_bridge','usb_serial_bridge.launch.py','esp32_port:='+str(port)]
            process=launcher(command,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
            emit('ATTEMPT_START',attempt=attempt,max_attempts=attempts,pid=process.pid,port=str(port),timeout_s=timeout)
            result=monitor.wait(process,timeout)
            monitor.close();monitor=None
            result['uart_log_tail']=uart_log_evidence(directory/f'attempt_{attempt}.log')
            if not result['ready'] and result['uart_log_tail']['unterminated_input_mentions']:
                result['reasons'].append('UART RX lacks newline framing; oversized input discarded, see prefix_hex in attempt log')
            if result['ready']:
                result.update(attempt=attempt,pid=process.pid,log_dir=str(directory),port=str(port))
                emit('UART_READY',**result)
                publish_result(result)
                # Stay in pane as the owner until the operator stops the session.
                code=process.wait()
                emit('BRIDGE_EXIT',returncode=code)
                return code if code else 0
            emit('ATTEMPT_FAILED',attempt=attempt,**result)
            stop(process,emit);process=None
            output.close();output=None
            free_port(port)  # Refuse the next open unless the old FD is closed.
            if result.get('fatal'):
                break
        result={'ready':False,'reasons':result['reasons'],'uart_log_tail':result.get('uart_log_tail'),
                'attempts_used':attempt,'log_dir':str(directory)}
        emit('EXHAUSTED',**result)
        publish_result(result)
        return 4
    except (KeyboardInterrupt, Exception) as error:
        emit('ABORT',reason=str(error) or 'operator interrupt')
        publish_result({'ready':False,'reasons':[str(error) or 'operator interrupt'],'log_dir':str(directory)})
        return 4
    finally:
        if monitor is not None:
            monitor.close()
        if process is not None:
            stop(process,emit)
        if output is not None:
            output.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=Path,required=True)
    parser.add_argument('--log-dir',type=Path,required=True)
    parser.add_argument('--ready-file',type=Path,required=True)
    parser.add_argument('--attempts',type=int,choices=range(1,4),default=3)
    parser.add_argument('--timeout',type=float,default=18)
    args=parser.parse_args()
    if not args.port.exists() or not 2<=args.timeout<=30:
        parser.error('Port must exist and timeout must be within 2..30 seconds')
    args.ready_file.parent.mkdir(parents=True,exist_ok=True)
    if args.ready_file.exists():
        parser.error('Ready file already exists; choose a new startup log directory')
    # Advisory supervisor lock + exclusive pyserial open prevent two owned
    # launchers. fuser additionally detects non-cooperating/manual readers.
    lock_name='totet-uart-'+hashlib.sha256(str(args.port.resolve()).encode()).hexdigest()[:16]+'.lock'
    fd=os.open('/tmp/'+lock_name,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error('Another UART startup supervisor owns this port; no Bridge started')
        interrupted=False
        def request_stop(*_):
            nonlocal interrupted
            if not interrupted:
                interrupted=True
                raise KeyboardInterrupt()
        for sig in (signal.SIGINT,signal.SIGTERM,signal.SIGHUP):
            signal.signal(sig,request_stop)
        return startup(args.port,args.log_dir,args.ready_file,args.attempts,args.timeout)


if __name__=='__main__':
    raise SystemExit(main())
