"""Regressions from independent review. Every ROS fixture is domain181 only."""
import hashlib
import json
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
import numpy as np
import pytest
from totet_hybrid_ai import models
from totet_hybrid_ai.sensors import SensorStore
from totet_hybrid_ai.supervisor import Supervisor
from test_models import fixture


def test_sparse_external_weights_rejected_before_runtime(tmp_path,monkeypatch):
    import onnx
    from onnx import helper,TensorProto
    manifest,data=fixture(tmp_path)
    values=helper.make_tensor('weights',TensorProto.FLOAT,[12],[.25]*12)
    values.ClearField('float_data');values.data_location=TensorProto.EXTERNAL
    for key,value in [('location','unhashed.bin'),('offset','0'),('length','48')]:
        item=values.external_data.add();item.key=key;item.value=value
    indices=helper.make_tensor('indices',TensorProto.INT64,[12],list(range(12)))
    graph=helper.make_graph([helper.make_node('Identity',['weights'],['output'])],'SPARSE_TEST_ONLY',
        [helper.make_tensor_value_info('observation',TensorProto.FLOAT,[1,2,144])],
        [helper.make_tensor_value_info('output',TensorProto.FLOAT,[1,12])])
    graph.sparse_initializer.append(helper.make_sparse_tensor(values,indices,[1,12]))
    model=helper.make_model(graph,opset_imports=[helper.make_opsetid('',17)],ir_version=10)
    path=tmp_path/'model.onnx';path.write_bytes(model.SerializeToString())
    (tmp_path/'unhashed.bin').write_bytes(np.full(12,.25,np.float32).tobytes())
    data['sha256']=models.digest(path);manifest.write_text(json.dumps(data));monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError,match='EXTERNAL_WEIGHTS'):models.load_manifest(manifest,allow_test=True)


def test_runtime_reads_immutable_verified_bytes(tmp_path):
    import onnxruntime as ort
    assert hasattr(models,'verified_model_bytes'), 'runtime hash-then-open race unhandled'
    manifest,_=fixture(tmp_path);spec=models.load_manifest(manifest,allow_test=True)
    raw=models.verified_model_bytes(spec)
    assert isinstance(raw,bytes) and hashlib.sha256(raw).hexdigest()==spec.metadata['sha256']
    # Swap the file after validation. The accepted bytes remain the reviewed graph.
    __import__('pathlib').Path(spec.path).write_bytes(b'changed_after_validation')
    opts=ort.SessionOptions();opts.intra_op_num_threads=opts.inter_op_num_threads=1
    session=ort.InferenceSession(raw,sess_options=opts,providers=['CPUExecutionProvider'])
    out=session.run(None,{'observation':np.zeros((1,2,144),np.float32)})[0]
    assert np.array_equal(out,np.full((1,12),.25,np.float32))
    with pytest.raises(ValueError,match='CHANGED'):models.verified_model_bytes(spec)


def test_worker_has_enforced_memory_boundary_without_host_oom():
    assert hasattr(models,'apply_worker_limits'), 'worker has no memory cap'
    script='''from totet_hybrid_ai.models import apply_worker_limits
import resource
apply_worker_limits(128)
assert resource.getrlimit(resource.RLIMIT_AS)==(134217728,134217728)
try: bytearray(268435456)
except MemoryError: print('ALLOC_BLOCKED')
else: raise SystemExit('MEMORY_LIMIT_NOT_ENFORCED')
'''
    p=subprocess.run([sys.executable,'-c',script],capture_output=True,text=True,timeout=5)
    assert p.returncode==0 and 'ALLOC_BLOCKED' in p.stdout,(p.stdout,p.stderr)


def test_rejected_packets_never_lower_stamp_watermark():
    store=SensorStore()
    for stamp,want in [(100.,'FRESH'),(99.8,'INVALID'),(99.9,'INVALID'),(100.,'INVALID'),(100.1,'FRESH')]:
        store.update('scan',{},stamp,'laser',10.)
        assert store.health('scan',1,10.01,100.11)['state']==want


def test_fallback_withholds_all_ai_outputs_and_disagreement():
    sensors={k:{'valid':True,'state':'FRESH'} for k in ('scan','odom')}
    rl={'valid':True,'received_mono':10,'input_received_mono':9.99,'output':[.04,0], 'frame':'base_link'}
    nav={'valid':True,'received_mono':10,'linear':.02,'angular':0,'frame':'base_link'}
    snap=Supervisor().evaluate(sensors,True,{'rl':rl},10,nav=nav)
    assert snap['state']=='MODEL_BLOCKED'
    assert not snap['models']['rl']['valid'] and snap['models']['rl']['output'] is None
    assert not snap['disagreement']['valid']


def test_dashboard_shutdown_reaps_already_accepted_clients():
    from totet_hybrid_ai.dashboard import Dashboard
    server=Dashboard(lambda:{'generated_mono':time.monotonic(),'provenance':'SYNTHETIC_TEST_ONLY'},port=0).start()
    client=socket.create_connection(('127.0.0.1',server.port),timeout=2)
    try:
        client.sendall(b'GET /api/status HTTP/1.0\r\n');time.sleep(.1)
        server.close()
        assert not any(t.name=='hybrid-http-client' and t.is_alive() for t in threading.enumerate())
        try:client.sendall(b'\r\n');data=client.recv(4096)
        except OSError:data=b''
        assert b'200 OK' not in data
    finally:client.close();server.close()


@pytest.fixture
def isolated_node():
    import rclpy
    from totet_hybrid_ai.node import HybridNode
    ctx=rclpy.context.Context();ctx.init(args=[],domain_id=181)
    node=HybridNode(context=ctx,parameter_overrides=[rclpy.parameter.Parameter('dashboard_port',value=0)],
        cli_args=['--ros-args','-r','/scan:=/phase2_scan'])
    try:yield node,ctx
    finally:node.destroy_node();ctx.shutdown()


def test_remapped_scan_uses_actual_subscription_graph(isolated_node):
    import rclpy
    from rclpy.node import Node
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import LaserScan
    node,ctx=isolated_node;pubnode=Node('phase2_fixture',context=ctx)
    pubnode.create_publisher(LaserScan,'/phase2_scan',qos_profile_sensor_data)
    try:
        end=time.monotonic()+3
        while time.monotonic()<end:
            node.graph_health()
            if node.store.graph.get('scan',(0,))[0]>0:break
            rclpy.spin_once(node,timeout_sec=.02)
        assert node.store.graph['scan'][0]==1
    finally:pubnode.destroy_node()


def test_mixed_pose_frame_invalidates_rl_subgoal(isolated_node):
    from nav_msgs.msg import Path
    from geometry_msgs.msg import PoseStamped
    node,_=isolated_node;path=Path();path.header.frame_id='map';path.header.stamp=node.get_clock().now().to_msg()
    pose=PoseStamped();pose.header.frame_id='odom';pose.pose.position.x=.5;path.poses=[pose]
    node.plan(path);now=time.monotonic();node.store.set_graph('plan',1)
    assert not node.store.health('plan',now=now,ros_now=node.get_clock().now().nanoseconds*1e-9)['valid']


def test_tick_evaluates_after_sampling_concurrent_worker_reply(isolated_node,monkeypatch):
    node,_=isolated_node;sampled=[];evaluated=[]
    original_results=node.runner.results;original_evaluate=node.supervisor.evaluate
    def results():
        sampled.append(time.monotonic());return original_results()
    def evaluate(sensors,tf_valid,models,now,*args):
        evaluated.append(now);return original_evaluate(sensors,tf_valid,models,now,*args)
    monkeypatch.setattr(node.runner,'results',results);monkeypatch.setattr(node.supervisor,'evaluate',evaluate)
    node.tick()
    assert evaluated and sampled and evaluated[0]>=sampled[0]


def test_optional_sensor_expiring_during_tick_withholds_cached_result(isolated_node,monkeypatch):
    from totet_hybrid_ai.sensors import Sample
    node,_=isolated_node;now=time.monotonic()
    node.store.samples['scan']=Sample(None,100.,'base_link',now,True,'',None)
    requirements=['scan','odom','imu']
    node.runner.specs={k:SimpleNamespace(metadata={'required_sensors':requirements}) for k in ('dl','rl')}
    node.last_offered={k:now for k in ('dl','rl')}
    def health(name,**kwargs):
        # Keep all inputs within the .2 s synchronization window so only the
        # IMU crossing freshness during this tick can reject the cached result.
        return {'valid':True,'state':'FRESH','age_sec':.499 if name=='imu' else .300,
                'header_age_sec':.499 if name=='imu' else .300,'frame':'base_link'}
    monkeypatch.setattr(node.store,'health',health)
    def prepare(health):
        node.tf_valid=True;node.scan_cache={'points':np.zeros((0,2),np.float32)};time.sleep(.01)
        return None,{}
    monkeypatch.setattr(node,'prepare',prepare)
    monkeypatch.setattr(node.store,'synchronized',lambda *args:{'valid':True})
    monkeypatch.setattr(node.runner,'results',lambda:{k:{'valid':True,'state':'VALID',
        'received_mono':time.monotonic(),'input_received_mono':time.monotonic()-.300,
        'output':[.04,0],'frame':'base_link'} for k in ('dl','rl')})
    node.tick();snapshot=node.snapshot()
    assert not snapshot['sensors']['imu']['valid']
    assert snapshot['state']!='READY_SHADOW' and not snapshot['models']['rl']['valid']
    assert snapshot['models']['rl']['reason']=='MODEL_INPUT_NOT_FRESH: imu'
