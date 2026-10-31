from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    return LaunchDescription([DeclareLaunchArgument('operator_key_path',default_value=''),
        Node(package='totet_command_arbiter',executable='command_arbiter',name='totet_command_arbiter',
             parameters=[{'operator_key_path':ParameterValue(LaunchConfiguration('operator_key_path'),value_type=str)}]),
        Node(package='totet_command_arbiter',executable='nav2_command_input',name='totet_nav2_command_input')])
