"""Only command ownership/client contracts; no encoder callback/data/test."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from totet_command_arbiter.client import LeaseInput

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('keyboard_boundary',ROOT/'tools/safe_keyboard_teleop.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def test_keyboard_send_emits_private_envelope_only_with_own_selected_lease():
    from std_msgs.msg import String
    sent=[];node=object.__new__(m.Keyboard);node.require_bridge=True
    node.publisher=SimpleNamespace(publish=sent.append)
    node.lease_input=LeaseInput('KEYBOARD',lambda raw:node.publisher.publish(String(data=raw)),lambda:10.,lambda:100.)
    assert not node.send(.1,0.) and not sent
    node.lease_input.update('{"version":1,"issued_at":100,"phase":"SELECTED","active_source":"WEB","lease_id":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","armed":true,"healthy":true}')
    assert not node.send(.1,0.) and not sent
    node.lease_input.state['active_source']='KEYBOARD'
    assert node.send(.1,0.) and isinstance(sent[0],String)
    node.lease_input.state['armed']=False
    assert not node.send(.1,0.) and len(sent)==1


def test_nav2_launch_output_migration_is_opt_in_and_preserves_internal_dwb_route():
    from launch import LaunchContext
    from launch.actions import DeclareLaunchArgument
    from launch_ros.actions import Node
    spec=importlib.util.spec_from_file_location('nav_launch',ROOT/'src/pi_esp32_bridge/launch/nav2_conservative.launch.py')
    launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
    entities=launch.generate_launch_description().entities
    argument=next(e for e in entities if isinstance(e,DeclareLaunchArgument) and e.name=='command_output')
    assert ''.join(v.text for v in argument.default_value)=='/cmd_vel'
    smoother=next(e for e in entities if isinstance(e,Node) and getattr(e,'_Node__node_name',None) and e._Node__node_name=='velocity_smoother')
    ctx=LaunchContext();ctx.launch_configurations['command_output']='/command/nav2_raw'
    rules=[(''.join(x.perform(ctx) for x in a),''.join(x.perform(ctx) for x in b)) for a,b in smoother._Node__remappings]
    assert ('cmd_vel','cmd_vel_nav') in rules
    assert ('cmd_vel_smoothed','/command/nav2_raw') in rules
