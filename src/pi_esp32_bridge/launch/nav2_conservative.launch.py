from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
from launch.substitutions import PathJoinSubstitution


def generate_launch_description():
    use_sim_time = LaunchConfiguration('use_sim_time')
    params_file = LaunchConfiguration('params_file')
    extra_params_file = LaunchConfiguration('extra_params_file')
    map_file = LaunchConfiguration('map')
    command_output = LaunchConfiguration('command_output')
    localization_nodes = ['map_server', 'amcl']
    navigation_nodes = [
        'controller_server',
        'smoother_server',
        'planner_server',
        'behavior_server',
        'bt_navigator',
        'velocity_smoother',
    ]
    common = {
        'output': 'screen',
        'parameters': [params_file, extra_params_file,
                       {'use_sim_time': use_sim_time}],
    }
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('command_output', default_value='/command/nav2_raw',
                              description='Nav2 velocities go through the existing sole command arbiter'),
        DeclareLaunchArgument(
            'params_file',
            default_value=PathJoinSubstitution([
                FindPackageShare('pi_esp32_bridge'),
                'config',
                'nav2_conservative.yaml',
            ]),
        ),
        DeclareLaunchArgument(
            'map',
            description='Required absolute path to the explicitly selected map YAML',
        ),
        DeclareLaunchArgument(
            'extra_params_file',
            default_value=PathJoinSubstitution([
                FindPackageShare('pi_esp32_bridge'),
                'config',
                'nav2_noop_overlay.yaml',
            ]),
        ),
        Node(
            package='nav2_map_server', executable='map_server',
            name='map_server',
            output='screen',
            parameters=[params_file, extra_params_file,
                        {'use_sim_time': use_sim_time,
                                      'yaml_filename': map_file}],
        ),
        Node(package='nav2_amcl', executable='amcl', name='amcl', **common),
        Node(
            package='nav2_controller', executable='controller_server',
            name='controller_server', remappings=[('cmd_vel', 'cmd_vel_nav')],
            **common,
        ),
        Node(
            package='nav2_smoother', executable='smoother_server',
            name='smoother_server', **common,
        ),
        Node(
            package='nav2_planner', executable='planner_server',
            name='planner_server', **common,
        ),
        Node(
            package='nav2_behaviors', executable='behavior_server',
            name='behavior_server', remappings=[('cmd_vel', 'cmd_vel_nav')],
            **common,
        ),
        Node(
            package='nav2_bt_navigator', executable='bt_navigator',
            name='bt_navigator',
            # Existing API subscriber admits only the selected RVIZ session.
            remappings=[('goal_pose','/navigation/rviz_goal_admitted')], **common,
        ),
        Node(
            package='nav2_velocity_smoother', executable='velocity_smoother',
            name='velocity_smoother',
            remappings=[('cmd_vel', 'cmd_vel_nav'),
                        ('cmd_vel_smoothed', command_output)],
            **common,
        ),
        Node(
            package='nav2_lifecycle_manager', executable='lifecycle_manager',
            name='lifecycle_manager_localization', output='screen',
            parameters=[
                {'use_sim_time': use_sim_time},
                {'autostart': True},
                {'node_names': localization_nodes},
            ],
        ),
        Node(
            package='nav2_lifecycle_manager', executable='lifecycle_manager',
            name='lifecycle_manager_navigation', output='screen',
            parameters=[
                {'use_sim_time': use_sim_time},
                # Global costmap activation requires map -> base_link. The
                # tmux activation gate turns this manager's nodes on only after
                # the user supplies an AMCL initial pose.
                {'autostart': False},
                {'node_names': navigation_nodes},
            ],
        ),
    ])
