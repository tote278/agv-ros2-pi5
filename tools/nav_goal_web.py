#!/usr/bin/env python3
"""Small standalone Nav2 goal UI. It never sends a goal without a user request."""

import argparse
import io
import json
import math
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import rclpy
from action_msgs.msg import GoalInfo, GoalStatus, GoalStatusArray
from action_msgs.srv import CancelGoal
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav2_msgs.action import NavigateToPose
from PIL import Image
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from tf2_ros import Buffer, TransformListener
import yaml


TERMINAL_STATE = {
    GoalStatus.STATUS_SUCCEEDED: 'SUCCEEDED',
    GoalStatus.STATUS_CANCELED: 'CANCELED',
    GoalStatus.STATUS_ABORTED: 'FAILED',
}
ACTIVE_STATUS = {
    GoalStatus.STATUS_ACCEPTED,
    GoalStatus.STATUS_EXECUTING,
    GoalStatus.STATUS_CANCELING,
}


class MapInfo:
    def __init__(self, yaml_path):
        self.yaml_path = Path(yaml_path).expanduser().resolve()
        with self.yaml_path.open('r', encoding='utf-8') as stream:
            data = yaml.safe_load(stream)
        self.resolution = float(data['resolution'])
        self.origin = tuple(float(value) for value in data['origin'])
        image_path = Path(data['image'])
        if not image_path.is_absolute():
            image_path = self.yaml_path.parent / image_path
        self.image_path = image_path.resolve()
        image = Image.open(self.image_path).convert('L')
        self.width, self.height = image.size
        output = io.BytesIO()
        image.save(output, format='PNG')
        self.png = output.getvalue()

    def pixel_to_map(self, px, py):
        local_x = (float(px) + 0.5) * self.resolution
        local_y = (self.height - float(py) - 0.5) * self.resolution
        ox, oy, yaw = self.origin
        cosine = math.cos(yaw)
        sine = math.sin(yaw)
        return (
            ox + cosine * local_x - sine * local_y,
            oy + sine * local_x + cosine * local_y,
        )


def yaw_to_quaternion(yaw):
    return math.sin(yaw / 2.0), math.cos(yaw / 2.0)


def quaternion_to_yaw(q):
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z),
    )


class GoalUiNode(Node):
    def __init__(self, map_info):
        super().__init__('agv_nav_goal_ui')
        self.map_info = map_info
        self.lock = threading.Lock()
        self.action_client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.cancel_client = self.create_client(
            CancelGoal, '/navigate_to_pose/_action/cancel_goal')
        self.initial_pose_pub = self.create_publisher(
            PoseWithCovarianceStamped, '/initialpose', 10)
        self.create_subscription(
            PoseWithCovarianceStamped, '/amcl_pose', self._amcl_callback, 10)
        self.create_subscription(
            GoalStatusArray, '/navigate_to_pose/_action/status',
            self._status_callback, 10)
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.create_timer(0.5, self._update_tf_pose)

        self.state = 'IDLE'
        self.message = 'No goal sent'
        self.latest_goal = None
        self.current_pose = None
        self.have_amcl_pose = False
        self.distance_remaining = None
        self.navigation_time = None
        self.goal_handle = None

    def _amcl_callback(self, message):
        pose = message.pose.pose
        with self.lock:
            self.have_amcl_pose = True
            self.current_pose = {
                'x': pose.position.x,
                'y': pose.position.y,
                'yaw': quaternion_to_yaw(pose.orientation),
            }

    def _update_tf_pose(self):
        try:
            transform = self.tf_buffer.lookup_transform(
                'map', 'base_link', rclpy.time.Time())
        except Exception:
            return
        translation = transform.transform.translation
        rotation = transform.transform.rotation
        with self.lock:
            self.current_pose = {
                'x': translation.x,
                'y': translation.y,
                'yaw': quaternion_to_yaw(rotation),
            }

    def _status_callback(self, message):
        if not message.status_list:
            return
        latest = max(
            message.status_list,
            key=lambda item: (item.goal_info.stamp.sec,
                              item.goal_info.stamp.nanosec),
        )
        with self.lock:
            if latest.status in ACTIVE_STATUS:
                self.state = 'NAVIGATING'
                self.message = 'NavigateToPose goal active'
            elif self.state == 'NAVIGATING' and latest.status in TERMINAL_STATE:
                self.state = TERMINAL_STATE[latest.status]
                self.message = f'NavigateToPose result: {self.state}'

    def status_snapshot(self):
        with self.lock:
            return {
                'state': self.state,
                'message': self.message,
                'latest_goal': self.latest_goal,
                'current_pose': self.current_pose,
                'localized': self.have_amcl_pose and self.current_pose is not None,
                'nav2_ready': self.action_client.server_is_ready(),
                'distance_remaining': self.distance_remaining,
                'navigation_time': self.navigation_time,
                'map': {
                    'yaml': str(self.map_info.yaml_path),
                    'width': self.map_info.width,
                    'height': self.map_info.height,
                    'resolution': self.map_info.resolution,
                    'origin': self.map_info.origin,
                },
            }

    def send_goal(self, x, y, yaw_degrees):
        if not self.action_client.wait_for_server(timeout_sec=0.5):
            return False, 'Nav2 NavigateToPose action server is not ready'
        with self.lock:
            if self.state == 'NAVIGATING':
                return False, 'A goal is already active; cancel it first'
            self.state = 'NAVIGATING'
            self.message = 'Sending goal'
            self.distance_remaining = None
            self.navigation_time = None
            self.latest_goal = {
                'x': x, 'y': y, 'yaw_deg': yaw_degrees,
            }

        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x = float(x)
        goal.pose.pose.position.y = float(y)
        goal.pose.pose.orientation.z, goal.pose.pose.orientation.w = \
            yaw_to_quaternion(math.radians(float(yaw_degrees)))
        future = self.action_client.send_goal_async(
            goal, feedback_callback=self._feedback_callback)
        future.add_done_callback(self._goal_response_callback)
        return True, 'Goal request submitted'

    def _goal_response_callback(self, future):
        try:
            handle = future.result()
        except Exception as exc:
            with self.lock:
                self.state = 'FAILED'
                self.message = f'Goal request failed: {exc}'
            return
        if not handle.accepted:
            with self.lock:
                self.state = 'FAILED'
                self.message = 'Goal rejected by Nav2'
            return
        with self.lock:
            self.goal_handle = handle
            self.state = 'NAVIGATING'
            self.message = 'Goal accepted'
        result_future = handle.get_result_async()
        result_future.add_done_callback(self._result_callback)

    def _feedback_callback(self, feedback_message):
        feedback = feedback_message.feedback
        duration = feedback.navigation_time
        with self.lock:
            self.distance_remaining = float(feedback.distance_remaining)
            self.navigation_time = duration.sec + duration.nanosec / 1e9

    def _result_callback(self, future):
        try:
            status = future.result().status
            state = TERMINAL_STATE.get(status, 'FAILED')
        except Exception as exc:
            state = 'FAILED'
            message = f'Navigation result error: {exc}'
        else:
            message = f'Navigation {state.lower()}'
        with self.lock:
            self.state = state
            self.message = message
            self.goal_handle = None

    def cancel_all_goals(self):
        if not self.cancel_client.wait_for_service(timeout_sec=0.5):
            return False, 'Nav2 cancel service is not ready'
        request = CancelGoal.Request()
        request.goal_info = GoalInfo()  # Zero UUID/stamp means cancel all goals.
        future = self.cancel_client.call_async(request)
        future.add_done_callback(self._cancel_response_callback)
        return True, 'Cancel request submitted'

    def _cancel_response_callback(self, future):
        try:
            response = future.result()
            accepted = bool(response.goals_canceling)
        except Exception as exc:
            with self.lock:
                self.message = f'Cancel failed: {exc}'
            return
        with self.lock:
            if accepted:
                self.state = 'CANCELED'
                self.message = 'Cancel accepted by Nav2'
            else:
                self.message = 'No active Nav2 goal to cancel'

    def set_initial_pose(self, x, y, yaw_degrees):
        message = PoseWithCovarianceStamped()
        message.header.frame_id = 'map'
        message.header.stamp = self.get_clock().now().to_msg()
        message.pose.pose.position.x = float(x)
        message.pose.pose.position.y = float(y)
        message.pose.pose.orientation.z, message.pose.pose.orientation.w = \
            yaw_to_quaternion(math.radians(float(yaw_degrees)))
        message.pose.covariance[0] = 0.25
        message.pose.covariance[7] = 0.25
        message.pose.covariance[35] = math.radians(15.0) ** 2
        self.initial_pose_pub.publish(message)
        with self.lock:
            self.have_amcl_pose = False
            self.message = 'Initial pose submitted; waiting for AMCL'


INDEX_HTML = r'''<!doctype html>
<html><head><meta charset="utf-8"><title>TOTE AGV Nav2</title>
<style>
body{font-family:system-ui;background:#121820;color:#eef;margin:0;padding:18px}
.grid{display:grid;grid-template-columns:minmax(360px,2fr) minmax(300px,1fr);gap:18px}
.card{background:#1d2733;border-radius:10px;padding:14px}canvas{width:100%;background:#888;cursor:crosshair}
label{display:block;margin:8px 0 3px}input,button{font-size:16px;padding:9px;border-radius:5px;border:1px solid #607080}
input{width:90%}button{margin:10px 5px 0 0;font-weight:700}.go{background:#35a853}.cancel{background:#e4a11b}.stop{background:#c73737;color:white}
.state{font-size:25px;font-weight:800}.ok{color:#5ddd7d}.warn{color:#ffca58}pre{white-space:pre-wrap}.hint{color:#b9c8d8;font-size:14px}
@media(max-width:850px){.grid{grid-template-columns:1fr}}
</style></head><body>
<h1>TOTE AGV — Nav2 Goal</h1><div class="grid"><div class="card">
<canvas id="map"></canvas><p class="hint">Click map to fill X/Y. Y-axis inversion, resolution and origin come from the loaded map YAML.</p>
</div><div class="card"><div id="state" class="state">IDLE</div><pre id="status"></pre>
<label>X (m)</label><input id="x" type="number" step="0.01">
<label>Y (m)</label><input id="y" type="number" step="0.01">
<label>Yaw (degrees)</label><input id="yaw" type="number" step="1" value="0">
<button onclick="initialPose()">SET INITIAL POSE</button><br>
<button class="go" onclick="go()">GO TO GOAL</button>
<button class="cancel" onclick="cancelGoal()">CANCEL</button>
<button class="stop" onclick="cancelGoal()">STOP NAV</button>
<p class="hint">STOP NAV cancels the Nav2 action; it does not bypass the existing hardware/software safety. Hard stop command remains <b>agv-stop</b>.</p>
<pre id="message"></pre></div></div>
<script>
let meta=null,img=new Image(),goal=null,robot=null; const canvas=document.getElementById('map'),ctx=canvas.getContext('2d');
img.onload=()=>{canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;draw()}; img.src='/map.png';
function draw(){ctx.drawImage(img,0,0);if(goal)marker(goal,'#ff2d2d');if(robot)marker(robot,'#1d7cff')}
function mapToPixel(p){let o=meta.origin,r=meta.resolution,dx=p.x-o[0],dy=p.y-o[1],c=Math.cos(o[2]),s=Math.sin(o[2]);let lx=c*dx+s*dy,ly=-s*dx+c*dy;return{x:lx/r-.5,y:meta.height-ly/r-.5,yaw:(p.yaw||0)-o[2]}}
function marker(p,color){let q=mapToPixel(p),len=12;ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=3;ctx.beginPath();ctx.arc(q.x,q.y,5,0,Math.PI*2);ctx.fill();ctx.beginPath();ctx.moveTo(q.x,q.y);ctx.lineTo(q.x+len*Math.cos(-q.yaw),q.y-len*Math.sin(q.yaw));ctx.stroke()}
canvas.onclick=e=>{if(!meta)return;let rect=canvas.getBoundingClientRect(),px=(e.clientX-rect.left)*canvas.width/rect.width,py=(e.clientY-rect.top)*canvas.height/rect.height,o=meta.origin,r=meta.resolution,lx=(px+.5)*r,ly=(meta.height-py-.5)*r,c=Math.cos(o[2]),s=Math.sin(o[2]),x=o[0]+c*lx-s*ly,y=o[1]+s*lx+c*ly;document.getElementById('x').value=x.toFixed(3);document.getElementById('y').value=y.toFixed(3);goal={x:x,y:y,yaw:(+document.getElementById('yaw').value||0)*Math.PI/180};draw()}
function values(){return{x:+document.getElementById('x').value,y:+document.getElementById('y').value,yaw_deg:+document.getElementById('yaw').value}}
async function post(path,data={}){let r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}),j=await r.json();document.getElementById('message').textContent=j.message||JSON.stringify(j);if(!r.ok)throw Error(j.message);return j}
async function go(){let v=values();goal={x:v.x,y:v.y,yaw:v.yaw_deg*Math.PI/180};draw();try{await post('/api/goal',v)}catch(e){}}
async function initialPose(){try{await post('/api/initial_pose',values())}catch(e){}}
async function cancelGoal(){try{await post('/api/cancel')}catch(e){}}
async function poll(){try{let s=await(await fetch('/api/status')).json();meta=s.map;robot=s.current_pose;document.getElementById('state').textContent=s.state;document.getElementById('state').className='state '+(s.nav2_ready?'ok':'warn');document.getElementById('status').textContent=`Nav2: ${s.nav2_ready?'READY':'OFF'}\nLocalization: ${s.localized?'LOCALIZED':'NEEDS INITIAL POSE'}\nRobot: ${robot?robot.x.toFixed(3)+', '+robot.y.toFixed(3)+', '+(robot.yaw*180/Math.PI).toFixed(1)+' deg':'--'}\nRemaining: ${s.distance_remaining==null?'--':s.distance_remaining.toFixed(3)+' m'}\nTime: ${s.navigation_time==null?'--':s.navigation_time.toFixed(1)+' s'}\n${s.message}`;draw()}catch(e){}setTimeout(poll,500)}poll();
</script></body></html>'''


class RequestHandler(BaseHTTPRequestHandler):
    def __init__(self, node, *args, **kwargs):
        self.node = node
        super().__init__(*args, **kwargs)

    def log_message(self, fmt, *args):
        self.node.get_logger().info('HTTP ' + (fmt % args))

    def _json(self, status, payload):
        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/':
            body = INDEX_HTML.encode('utf-8')
            content_type = 'text/html; charset=utf-8'
        elif path == '/map.png':
            body = self.node.map_info.png
            content_type = 'image/png'
        elif path == '/api/status':
            self._json(200, self.node.status_snapshot())
            return
        else:
            self._json(404, {'message': 'Not found'})
            return
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length > 65536:
                raise ValueError('Request too large')
            payload = json.loads(self.rfile.read(length) or b'{}')
            path = urlparse(self.path).path
            if path == '/api/goal':
                ok, message = self.node.send_goal(
                    float(payload['x']), float(payload['y']),
                    float(payload['yaw_deg']))
            elif path == '/api/initial_pose':
                self.node.set_initial_pose(
                    float(payload['x']), float(payload['y']),
                    float(payload['yaw_deg']))
                ok, message = True, 'Initial pose published by user request'
            elif path == '/api/cancel':
                ok, message = self.node.cancel_all_goals()
            else:
                self._json(404, {'message': 'Not found'})
                return
            self._json(200 if ok else 409, {'ok': ok, 'message': message})
        except (KeyError, TypeError, ValueError) as exc:
            self._json(400, {'ok': False, 'message': f'Invalid request: {exc}'})


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--map', required=True)
    parser.add_argument('--bind', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=8088)
    parser.add_argument('--check', action='store_true')
    return parser.parse_args()


def main():
    args = parse_args()
    map_info = MapInfo(args.map)
    if args.check:
        x0, y0 = map_info.pixel_to_map(0, map_info.height - 1)
        print(f'MAP_OK yaml={map_info.yaml_path}')
        print(f'size={map_info.width}x{map_info.height} resolution={map_info.resolution}')
        print(f'origin={map_info.origin} bottom_left_pixel_center=({x0:.3f},{y0:.3f})')
        return

    rclpy.init()
    node = GoalUiNode(map_info)
    factory = lambda *items, **kwargs: RequestHandler(node, *items, **kwargs)
    server = ThreadingHTTPServer((args.bind, args.port), factory)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    node.get_logger().info(
        f'Goal UI: http://{args.bind}:{args.port} map={map_info.yaml_path}')
    node.get_logger().warn('No goal is sent automatically. User action is required.')
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        server.shutdown()
        server.server_close()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
