"""Static ultrasonic logger: subscribers + status client ONLY, never motion/ACK."""
import argparse
import datetime
import json
import time
from pathlib import Path
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import Float32
from std_srvs.srv import Trigger

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--duration',type=float,default=600)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
if args.output.exists(): raise SystemExit('Refuse overwrite')
if not 0<args.duration<=900: raise SystemExit('Duration must be <=900s')
rclpy.init(); node=Node('ultrasonic_static_observer')
started=time.monotonic(); future=None; requested=0.; last_states=None
log=args.output.open('x')
def record(kind,value):
    log.write(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'elapsed_sec':time.monotonic()-started,'kind':kind,'value':value},allow_nan=False)+'\n')
    log.flush()
subscriptions=[]
for channel in ('left','center','right'):
    for topic,unit in [(f'/ultrasonic_{channel}','mm'),(f'/ultrasonic/{channel}/distance_m','m')]:
        subscriptions.append(node.create_subscription(Float32,topic,
            lambda msg,channel=channel,unit=unit:record('distance',{'channel':channel,'unit':unit,'distance':msg.data}),
            qos_profile_sensor_data))
client=node.create_client(Trigger,'/ultrasonic/status')
def poll():
    global future,requested,last_states
    if future is not None:
        if time.monotonic()-requested>1:
            future.cancel(); future=None; record('status_timeout',{})
        return
    if not client.service_is_ready(): return
    future=client.call_async(Trigger.Request()); requested=time.monotonic()
    def done(f):
        global future,last_states
        if f is not future: return
        future=None
        try:
            response=f.result()
            if not response.success: record('status_error',{'message':response.message}); return
            data=json.loads(response.message); record('guard',data)
            states=tuple(data['channels'][c]['state'] for c in ('left','center','right'))
            if states!=last_states:
                last_states=states
                print(datetime.datetime.now(datetime.timezone.utc).isoformat(),states,
                      {c:data['channels'][c]['distance_m'] for c in ('left','center','right')},
                      'BLOCKED='+str(data['blocked']),flush=True)
        except Exception as error: record('status_error',{'message':str(error)})
    future.add_done_callback(done)
timer=node.create_timer(.25,poll)
try:
    print('READ_ONLY_SONAR_MONITOR_STARTED',flush=True)
    while rclpy.ok() and time.monotonic()-started<args.duration:
        rclpy.spin_once(node,timeout_sec=.1)
except KeyboardInterrupt: pass
finally:
    record('observer_finished',{})
    log.close(); node.destroy_node()
    if rclpy.ok(): rclpy.shutdown()
