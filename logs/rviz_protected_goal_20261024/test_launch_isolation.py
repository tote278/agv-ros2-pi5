import importlib.util
from pathlib import Path
from launch import LaunchContext

def test_launch_bt_goal_topic_is_not_rviz_topic():
 p=Path.cwd()/'src/pi_esp32_bridge/launch/nav2_conservative.launch.py'
 spec=importlib.util.spec_from_file_location('protected_nav_launch',p);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 description=mod.generate_launch_description()
 context=LaunchContext();context.launch_configurations.update(use_sim_time='false',command_output='/command/nav2_raw',params_file=str(Path.cwd()/'src/pi_esp32_bridge/config/nav2_conservative.yaml'),extra_params_file=str(Path.cwd()/'src/pi_esp32_bridge/config/nav2_noop_overlay.yaml'),map=str(Path.cwd()/'maps/totet_20261010_102243.yaml'))
 bt=[a for a in description.entities if getattr(a,'node_executable',None)=='bt_navigator'][0]
 bt._perform_substitutions(context)
 assert ('goal_pose','/navigation/disabled_direct_goal') in bt.expanded_remapping_rules

def test_default_launch_keeps_mux_as_only_cmd_vel_owner():
 p=Path.cwd()/'src/pi_esp32_bridge/launch/nav2_conservative.launch.py'
 spec=importlib.util.spec_from_file_location('protected_nav_defaults',p);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 description=mod.generate_launch_description();context=LaunchContext()
 for entity in description.entities:
  if getattr(entity,'name',None)=='command_output':entity.execute(context)
 assert context.launch_configurations['command_output']=='/command/nav2_raw'
