"""Optional keepout mask servers. This launch never starts Nav2 or moves the robot."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    mask = LaunchConfiguration('mask')
    params = LaunchConfiguration('params_file')
    return LaunchDescription([
        DeclareLaunchArgument('mask'),
        DeclareLaunchArgument(
            'params_file',
            default_value='/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/nav2_keepout_optional.yaml'),
        Node(
            package='nav2_map_server', executable='map_server',
            name='keepout_mask_server', output='screen',
            parameters=[params, {'yaml_filename': mask}],
        ),
        Node(
            package='nav2_map_server', executable='costmap_filter_info_server',
            name='costmap_filter_info_server', output='screen', parameters=[params],
        ),
        Node(
            package='nav2_lifecycle_manager', executable='lifecycle_manager',
            name='lifecycle_manager_keepout', output='screen',
            parameters=[{'use_sim_time': False}, {'autostart': True},
                        {'node_names': ['keepout_mask_server',
                                        'costmap_filter_info_server']}],
        ),
    ])
