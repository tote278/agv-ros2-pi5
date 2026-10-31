"""Enforce actual resolved publisher/type boundaries, including ROS remaps."""
import importlib
import importlib.util
import pytest


def module():
    assert importlib.util.find_spec('totet_hybrid_ai.interfaces'), 'Publisher guard missing'
    return importlib.import_module('totet_hybrid_ai.interfaces')


@pytest.mark.parametrize('topic,typ', [('/cmd_vel','geometry_msgs/msg/Twist'),
 ('/ai/rl/proposal','geometry_msgs/msg/Twist'),('/ai/motor','std_msgs/msg/Float32'),
 ('/ai/status','std_msgs/msg/String'),('/ai/status/extra','diagnostic_msgs/msg/DiagnosticArray')])
def test_wrong_name_or_type_rejected(topic,typ):
    with pytest.raises(ValueError): module().validate_publisher(topic,typ)


def test_diagnostic_typed_serialization():
    m=module();from rclpy.serialization import serialize_message,deserialize_message
    from diagnostic_msgs.msg import DiagnosticArray
    msg=m.diagnostic('supervisor',{'state':'WAITING_FOR_SENSORS','valid':False,'age_sec':None,
        'motion_permission':False,'frame':'base_link'},123.25)
    import rclpy
    ctx=rclpy.context.Context();ctx.init(args=[],domain_id=181)
    try:out=deserialize_message(serialize_message(msg),DiagnosticArray)
    finally:ctx.shutdown()
    assert out.header.stamp.sec==123 and out.header.stamp.nanosec==250000000
    assert out.status[0].level==b'\x02'
    values={x.key:x.value for x in out.status[0].values}
    assert values['motion_permission']=='false' and values['age_sec']=='unavailable'


def test_runtime_remap_escape_fails_before_publisher_created():
    m=module();import rclpy
    from diagnostic_msgs.msg import DiagnosticArray
    ctx=rclpy.context.Context();ctx.init(args=[],domain_id=181)
    node=m.GuardedNode('guard_test',context=ctx,cli_args=['--ros-args','-r','/ai/status:=/cmd_vel'])
    try:
        with pytest.raises(ValueError):node.create_publisher(DiagnosticArray,'/ai/status',1)
        assert not list(node.publishers)
    finally:node.destroy_node();ctx.shutdown()
