from pathlib import Path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare
from launch.substitutions import PathJoinSubstitution


ESP32_PORT = '/dev/ttyUSB0'
# Paths alone cannot commission: files remain absent until named physical review.
PRIVATE_APPROVAL_ROOT = Path.home()/'.config/totet/ultrasonic_commissioning'
APPROVAL_PATHS = {'commissioning_key_path':str(PRIVATE_APPROVAL_ROOT/'operator.key'),
                 'commissioning_certificate_path':str(PRIVATE_APPROVAL_ROOT/'commissioning_approval.json'),
                 'motion_certificate_path':str(PRIVATE_APPROVAL_ROOT/'motion_approval.json')}


def generate_launch_description():
    esp32_port = LaunchConfiguration('esp32_port')
    publish_odom_tf = LaunchConfiguration('publish_odom_tf')
    require_arbiter = LaunchConfiguration('require_command_arbiter')
    ultrasonic_role = LaunchConfiguration('ultrasonic_role')
    operator_paths = {name: LaunchConfiguration(name) for name in (
        'commissioning_key_path', 'commissioning_certificate_path', 'motion_certificate_path')}
    robot_config = PathJoinSubstitution([
        FindPackageShare('pi_esp32_bridge'), 'config', 'robot.yaml'
    ])
    return LaunchDescription([
        DeclareLaunchArgument(
            'esp32_port',
            default_value=ESP32_PORT,
            description='ESP32 USB serial port',
        ),
        DeclareLaunchArgument(
            'publish_odom_tf',
            default_value='true',
            description='Publish the dynamic odom -> base_link transform',
        ),
        DeclareLaunchArgument('require_command_arbiter',default_value='false',description='Enable strict arbiter migration boundary'),
        DeclareLaunchArgument('ultrasonic_role',default_value='OPTIONAL_TELEMETRY',description='Optional telemetry with motion blocked until independent STOP validation; LEGACY_INTERLOCK for rollback'),
        *[DeclareLaunchArgument(name, default_value=APPROVAL_PATHS[name],
            description='Private operator review path; no files or approvals are created; empty override disables')
            for name in operator_paths],
        Node(
            package='pi_esp32_bridge',
            executable='cmd_vel_usb',
            name='cmd_vel_usb',
            output='screen',
            parameters=[robot_config, {
                'port': esp32_port,
                'require_command_arbiter': ParameterValue(require_arbiter,value_type=bool),
                'ultrasonic_role': ParameterValue(ultrasonic_role,value_type=str),
                'publish_odom_tf': ParameterValue(
                    publish_odom_tf, value_type=bool
                ),
                **{name: ParameterValue(value, value_type=str)
                   for name, value in operator_paths.items()},
            }],
        ),
    ])
