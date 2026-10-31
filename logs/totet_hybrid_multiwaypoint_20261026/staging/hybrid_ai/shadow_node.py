"""Prepared Jazzy observer. Never launch on production in this stage.
Only debug String output; no command/Goal/ARM/cancel publishers or clients.
"""
import argparse,json,math,os,time
from pathlib import Path as FilePath
from .core import scan_to_rays,observation,fresh,project,check_trajectory
from .inference import IsolatedInference,ppo_worker

def main():
    p=argparse.ArgumentParser();p.add_argument('--gates',required=True);p.add_argument('--model',required=True);p.add_argument('--sha256',required=True);a=p.parse_args()
    gates=json.loads(FilePath(a.gates).read_text())
    if os.environ.get('ROS_DOMAIN_ID','0')=='7':p.error('PRODUCTION_DOMAIN_BLOCKED_STAGED_ONLY')
    if not all(gates.get(k) is True for k in ('operator_shadow_approved','quality_qualified','ray_contract_verified','timing_tf_verified')):
        p.error('SHADOW_GATES_NOT_VERIFIED')
    import rclpy
    from rclpy.node import Node
    from rclpy.time import Time
    from rclpy.qos import qos_profile_sensor_data,QoSProfile,DurabilityPolicy,ReliabilityPolicy
    from sensor_msgs.msg import LaserScan
    from nav_msgs.msg import Odometry,Path,OccupancyGrid
    from geometry_msgs.msg import Twist
    from std_msgs.msg import String
    from tf2_ros import Buffer,TransformListener
    import numpy as np
    def yaw(q):
        values=(q.x,q.y,q.z,q.w)
        if not all(math.isfinite(v) for v in values) or abs(sum(v*v for v in values)-1.)>.001 or abs(q.x)>.01 or abs(q.y)>.01:
            raise ValueError('NONPLANAR_OR_INVALID_QUATERNION')
        return math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z))
    class Observer(Node):
        def __init__(self):
            super().__init__('totet_nav_ai_shadow');self.inputs={};self.arrival={};self.tf=Buffer();self.listener=TransformListener(self.tf,self)
            self.policy=IsolatedInference(ppo_worker,(a.model,a.sha256));self.out=self.create_publisher(String,'/totet_nav_ai_shadow/diagnostics',10)
            for typ,topic,key in [(LaserScan,'/scan','scan'),(Odometry,'/odometry/filtered','odom'),(Path,'/plan','path'),(Twist,'/command/nav2_raw','nav2')]:
                self.create_subscription(typ,topic,lambda m,k=key:self.receive(k,m),qos_profile_sensor_data)
            qos=QoSProfile(depth=1,durability=DurabilityPolicy.TRANSIENT_LOCAL,reliability=ReliabilityPolicy.RELIABLE)
            for topic,key in [('/global_costmap/costmap','global'),('/local_costmap/costmap','local')]:
                self.create_subscription(OccupancyGrid,topic,lambda m,k=key:self.receive(k,m),qos)
            self.create_timer(.2,self.tick)
        def receive(self,key,msg):self.inputs[key]=msg;self.arrival[key]=time.monotonic()
        def tick(self):
            data={'valid':False,'mode':'SHADOW_ONLY','grants_motion':False,'motor_output':False,'proposed_trajectory_map':[]}
            try:
                started=time.monotonic()
                required=['scan','odom','path','nav2','global','local']
                if not all(k in self.inputs for k in required):raise ValueError('WAIT_INPUTS')
                now=self.get_clock().now().nanoseconds*1e-9
                age=lambda h:now-(h.stamp.sec+h.stamp.nanosec*1e-9)
                for k in required:fresh(time.monotonic()-self.arrival[k],2. if k in ('path','global') else .5)
                scan=self.inputs['scan'];odom=self.inputs['odom'];path=self.inputs['path'];nav=self.inputs['nav2']
                for h,limit in [(scan.header,.5),(odom.header,.5),(path.header,2.)]:fresh(age(h),limit)
                if path.header.frame_id!='map' or odom.header.frame_id!='odom' or odom.child_frame_id!='base_link':raise ValueError('FRAME_MISMATCH')
                stamp=Time.from_msg(scan.header.stamp)
                base=self.tf.lookup_transform('map','base_link',stamp);laser=self.tf.lookup_transform('base_link',scan.header.frame_id,stamp)
                fresh(age(base.header),.5)
                # Static laser transform stamp0 is allowed only from TF lookup at scan time.
                pose=[base.transform.translation.x,base.transform.translation.y,yaw(base.transform.rotation)]
                lt=laser.transform;ranges,mask=scan_to_rays({'ranges':scan.ranges,'angle_min':scan.angle_min,'angle_increment':scan.angle_increment,'range_min':scan.range_min,'range_max':scan.range_max},(lt.translation.x,lt.translation.y,yaw(lt.rotation)),gates['ray_contract_verified'])
                if abs(lt.translation.z-.15)>.02:raise ValueError('LASER_HEIGHT_CONTRACT_NOT_VERIFIED')
                if abs(odom.header.stamp.sec+odom.header.stamp.nanosec*1e-9-(scan.header.stamp.sec+scan.header.stamp.nanosec*1e-9))>.2:raise ValueError('SENSOR_TIME_SKEW')
                vel=[odom.twist.twist.linear.x,odom.twist.twist.angular.z];previous=[2*nav.linear.x/.1-1,nav.angular.z/.3]
                if not np.isfinite(previous).all() or any(abs(x)>1.0001 for x in previous):raise ValueError('REFERENCE_ACTION_INVALID')
                points=np.array([[v.pose.position.x,v.pose.position.y] for v in path.poses]);obs=observation(ranges,mask,pose,vel,previous,points)
                action=self.policy.predict(obs,timeout=.1);trajectory=project(pose,vel,action)
                ref_action=[2*nav.linear.x/.1-1,nav.angular.z/.3];reference=project(pose,vel,ref_action)
                checks=[];ref_checks=[]
                for key in ('global','local'):
                    g=self.inputs[key];fresh(age(g.header),2. if key=='global' else 1.)
                    if g.header.frame_id not in ('map','odom'):raise ValueError('COSTMAP_FRAME_INVALID')
                    t=self.tf.lookup_transform(g.header.frame_id,'map',stamp) if g.header.frame_id!='map' else None
                    tr=(t.transform.translation.x,t.transform.translation.y,yaw(t.transform.rotation)) if t else (0.,0.,0.)
                    if t:fresh(age(t.header),.5)
                    q=g.info.origin
                    grid={'frame':g.header.frame_id,'resolution':g.info.resolution,'width':g.info.width,'height':g.info.height,'origin':[q.position.x,q.position.y,yaw(q.orientation)],'data':list(g.data),'age':age(g.header)}
                    # Conservative research margin; not a measured envelope or physical certificate.
                    checks.append(check_trajectory(trajectory,grid,tr,.03));ref_checks.append(check_trajectory(reference,grid,tr,.03))
                valid=all(x['state']=='CHECKED_CLEAR_ESTIMATE' for x in checks)
                ref_ok=all(x['state']=='CHECKED_CLEAR_ESTIMATE' for x in ref_checks)
                if time.monotonic()-started>.2:raise ValueError('END_TO_END_OBSERVER_TIMEOUT')
                data.update(valid=valid,proposed_trajectory_map=trajectory if valid else [],rejected_candidate_map=trajectory if not valid else [],checks=checks,nav2_reference_checks=ref_checks,
                    nav2_reference_kind='VELOCITY_PROJECTION_NOT_INTERNAL_DWB_CANDIDATE',
                    comparison='DWB_PREFERRED' if ref_ok and not valid else 'OBSERVER_ONLY_NO_SELECTION' if ref_ok else 'UNCERTAIN_NO_AI_SELECTION',
                    path_deviation_m=min(float(np.linalg.norm(points-np.asarray(pose)[:2],axis=1).min()),1e6),
                    local_heading_rad=math.atan2(float(obs[74]),float(obs[73])),
                    previous_action_semantics='NAV2_OBSERVED_REFERENCE_PROXY_NOT_POLICY_EXECUTED_ACTION',
                    waypoint_context='Current /plan endpoint; mission ID not trusted unless separate bound snapshot provided',
                    physical_safety_certified=False)
            except Exception as error:data.update(valid=False,reason=str(error),proposed_trajectory_map=[])
            msg=String();msg.data=json.dumps(data,allow_nan=False);self.out.publish(msg)
    rclpy.init();node=Observer()
    try:rclpy.spin(node)
    finally:node.policy.close();node.destroy_node();rclpy.shutdown()
if __name__=='__main__':main()
