"""Starts one observer only; no production sensors/controllers/action clients."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('dashboard_port',default_value='8787'),
        DeclareLaunchArgument('run_duration_sec',default_value='30.0'),
        Node(package='totet_hybrid_ai',executable='hybrid_observer',name='hybrid_observer',namespace='/ai',
             output='screen',parameters=[{
                 'dashboard_port':ParameterValue(LaunchConfiguration('dashboard_port'),value_type=int),
                 'run_duration_sec':ParameterValue(LaunchConfiguration('run_duration_sec'),value_type=float)}])])
