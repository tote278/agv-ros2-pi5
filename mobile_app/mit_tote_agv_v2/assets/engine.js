/* Pure offline state/math: no networking and no ROS dependency. */
"use strict";
(function(root){
  const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
  function validHost(host){return typeof host==="string"&&host.length<=253&&/^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?)(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?)*$/.test(host)&&(!/^\d+(\.\d+){3}$/.test(host)||host.split('.').every(x=>Number(x)<=255));}
  class ElapsedTimer{
    constructor(now=()=>performance.now()){this.now=now;this.accumulated=0;this.started=null;}
    start(){if(this.started===null)this.started=this.now();}
    pause(){if(this.started!==null){this.accumulated+=Math.max(0,this.now()-this.started);this.started=null;}}
    reset(){this.accumulated=0;this.started=null;}
    value(){return this.accumulated+(this.started===null?0:Math.max(0,this.now()-this.started));}
    text(){const s=Math.floor(this.value()/1000);return [Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(x=>String(x).padStart(2,'0')).join(':');}
  }
  class Simulator{
    constructor(){this.reset();}
    reset(){this.pose={available:true,frame:'map',x:-1.5,y:-1,yaw_deg:0};this.v=0;this.w=0;this.left=0;this.right=0;this.goal=null;this.nav='IDLE';this.trail=[];this.obstacles=[{x:.7,y:.6,r:.35},{x:-.6,y:1.7,r:.25}];}
    manual(v,w){this.goal=null;this.nav='IDLE';this.v=v;this.w=w;}
    stop(){this.v=this.w=0;if(this.goal)this.nav='CANCELED';this.goal=null;}
    go(goal){this.goal={...goal};this.nav='NAVIGATING';}
    update(dt){
      dt=clamp(dt,0,.1);const wrap=a=>((a+180)%360+360)%360-180;
      if(this.goal){const dx=this.goal.x-this.pose.x,dy=this.goal.y-this.pose.y,d=Math.hypot(dx,dy);const error=wrap((d>.04?Math.atan2(dy,dx)*180/Math.PI:this.goal.yaw_deg)-this.pose.yaw_deg);this.w=clamp(error*Math.PI/180*2,-.6,.6);this.v=d>.04&&Math.abs(error)<25?Math.min(.2,d):0;
        if(d<=.04&&Math.abs(error)<2){this.v=this.w=0;this.goal=null;this.nav='SUCCEEDED';}}
      const yaw=this.pose.yaw_deg*Math.PI/180;
      const next={x:this.pose.x+this.v*Math.cos(yaw)*dt,y:this.pose.y+this.v*Math.sin(yaw)*dt};
      const blocked=this.obstacles.some(o=>Math.hypot(next.x-o.x,next.y-o.y)<o.r+.18)||Math.abs(next.x)>3.6||Math.abs(next.y)>2.6;
      if(blocked&&this.v!==0){this.stop();this.nav='BLOCKED';return;}
      this.pose.x=next.x;this.pose.y=next.y;this.pose.yaw_deg=wrap(this.pose.yaw_deg+this.w*dt*180/Math.PI);
      const vl=this.v-this.w*.218/2,vr=this.v+this.w*.218/2;
      this.left+=vl/(2*Math.PI*.034)*747.8*dt;this.right-=vr/(2*Math.PI*.034)*749.2*dt;
      if(this.v||this.w){this.trail.push([next.x,next.y]);if(this.trail.length>800)this.trail.shift();}
    }
    snapshot(){const rpm=v=>v/(2*Math.PI*.034)*60;const scalar=value=>({available:true,value});return {
      connected:true,mock:true,ros_ready:true,mode:'NAVIGATION',pose:{...this.pose},nav_state:this.nav,navigation_ready:true,localization_state:'LOCALIZED',map_loaded:true,selected_map:{valid:true,yaml:'MÔ PHỎNG NỘI BỘ'},
      safety_available:true,safety_stop:!this.v&&!this.w,control:{commands_enabled:true,live_locked:false},command_state:this.goal?'NAVIGATING':this.v||this.w?'MANUAL':'IDLE',
      nav_feedback:{distance_remaining:this.goal?Math.hypot(this.goal.x-this.pose.x,this.goal.y-this.pose.y):null,navigation_time_sec:null},
      health:{esp32:'OK',lidar:'OK',imu:'OK',odometry:'OK',ekf:'OK',map:'OK',amcl:'OK',nav2:'OK',safety:'OK',battery:'OK'},
      rates:{odom_hz:20,scan_hz:10,imu_hz:20,filtered_odom_hz:20,map_hz:.5},
      battery:{available:true,voltage:11.8,percent:77.8,current:.2,power:2.36},
      esp32:{available:true,telemetry:{encoder_left:scalar(Math.round(this.left)),encoder_right:scalar(Math.round(this.right)),rpm_left:scalar(rpm(this.v-this.w*.218/2)),rpm_right:scalar(rpm(this.v+this.w*.218/2)),pwm_left:scalar(this.v||this.w?120:0),pwm_right:scalar(this.v||this.w?120:0)}},
      imu:{available:true,angular_velocity:[0,0,this.w],linear_acceleration:[0,0,9.81]},odom:{available:true,...this.pose},filtered_odom:{available:true,...this.pose},system:{cpu_percent:18,ram_percent:22,pi_temp_c:51},
    };}
  }
  const api={clamp,validHost,ElapsedTimer,Simulator};if(typeof module!=="undefined")module.exports=api;else root.ToteEngine=api;
})(globalThis);
