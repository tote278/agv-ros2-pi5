import rclpy,time,json,datetime
from pathlib import Path
from std_msgs.msg import Bool,Int32,String
from std_srvs.srv import Trigger
rclpy.init();n=rclpy.create_node('totet_one_stop_verification');samples={};subs=[];report={'stop_publish_count':0,'ack_sequence_numeric':None,'sequence_verification':'Bridge accepts ACK only for current _stop_ack_sequence; numeric value not exposed'}
for topic,typ in [('/command/status',String),('/motor_pwm_left',Int32),('/motor_pwm_right',Int32),('/esp32_safety',Bool)]:
 def cb(msg,t=topic):samples[t]=(time.monotonic(),json.loads(msg.data) if t=='/command/status' else msg.data)
 subs.append(n.create_subscription(typ,topic,cb,10))
pub=n.create_publisher(Bool,'/command/stop',1);client=n.create_client(Trigger,'/robot/safety_status')
def spin(sec):
 end=time.monotonic()+sec
 while time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.02)
def safety():
 f=client.call_async(Trigger.Request());end=time.monotonic()+1
 while not f.done() and time.monotonic()<end:rclpy.spin_once(n,timeout_sec=.02)
 if not f.done() or not f.result().success:raise RuntimeError('Safety read timeout/failure')
 return json.loads(f.result().message)
def topology():
 return {'pub':[x.node_name for x in n.get_publishers_info_by_topic('/cmd_vel')],'sub':[x.node_name for x in n.get_subscriptions_info_by_topic('/cmd_vel')],'stop_sub':[x.node_name for x in n.get_subscriptions_info_by_topic('/command/stop')]}
def idle(after=0):
 now=time.monotonic()
 if any(t not in samples or now-samples[t][0]>.5 or samples[t][0]<after for t in ['/command/status','/motor_pwm_left','/motor_pwm_right','/esp32_safety']):return False
 m=samples['/command/status'][1]
 return m.get('armed') is False and all(m.get(k) is None for k in ['active_source','requested_source','lease_id','pending_lease_id']) and m.get('last_output')==[0.,0.] and samples['/motor_pwm_left'][1]==samples['/motor_pwm_right'][1]==0 and samples['/esp32_safety'][1] is True
try:
 assert client.wait_for_service(timeout_sec=3),'No safety service'
 spin(2);before=safety();graph=topology();report['before']=before;report['topology_before']=graph
 assert graph=={'pub':['totet_command_arbiter'],'sub':['cmd_vel_usb'],'stop_sub':['totet_command_arbiter']},'Topology mismatch'
 assert idle(),'Not fresh idle'
 assert before['core_telemetry_fresh'] and not before['uart']['stop_confirmation_pending'],'Core/STOP pending'
 context=before['context'];reason=before['manual_approval']['reason'];gen=samples['/command/status'][1]['generation'];baseline=before['stop_transaction']['last_stop_ack_mono']
 report['issued_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();issued=time.monotonic();report['issued_mono']=issued
 pub.publish(Bool(data=True));report['stop_publish_count']=1
 end=issued+4.5;passed=False
 while time.monotonic()<end:
  spin(.08);s=safety();tx=s['stop_transaction'];sent=tx['last_stop_sent_mono'];ack=tx['last_stop_ack_mono'];now=time.monotonic()
  report['after']=s;report['observed_mono']=now
  if s['context']!=context:raise RuntimeError('Bridge context changed')
  if s['manual_approval']['reason']!=reason:raise RuntimeError('Revocation reason changed')
  if sent and ack and issued<=sent<=ack<=now and ack>baseline and now-ack<=5 and s['core_telemetry_fresh'] and not s['uart']['stop_confirmation_pending'] and idle(ack) and samples['/command/status'][1]['generation']!=gen:
   passed=True;report['latency_ms']=(ack-sent)*1000;report['ack_age_sec']=now-ack;break
 report['topology_after']=topology();report['samples']=samples
 report['result']='STOP_HANDSHAKE_PASS' if passed and report['topology_after']==graph else 'STOP_HANDSHAKE_FAIL'
except Exception as e:report['result']='STOP_HANDSHAKE_FAIL';report['error']=str(e)
finally:
 Path('logs/mapping_static_20261020/one_stop_result.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));n.destroy_node();rclpy.shutdown()
