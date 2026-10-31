from launch import LaunchDescription
from launch_ros.actions import Node
from launch.substitutions import PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    robot_config = PathJoinSubstitution([
        FindPackageShare('pi_esp32_bridge'), 'config', 'robot.yaml'
    ])
    return LaunchDescription([
        Node(
            package='pi_esp32_bridge',
            executable='cmd_vel_usb',
            name='cmd_vel_usb',
            output='screen',
            parameters=[robot_config, {'port': '/dev/ttyUSB0'}],
        ),
    ])
