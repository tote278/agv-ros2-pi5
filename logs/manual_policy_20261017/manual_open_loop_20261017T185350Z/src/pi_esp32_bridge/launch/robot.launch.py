import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo
from launch.actions import OpaqueFunction, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


ESP32_PORT = '/dev/ttyUSB0'
LIDAR_PORT = '/dev/ttyUSB1'


def device_preflight(context, esp32_port, lidar_port):
    esp32_path = context.perform_substitution(esp32_port)
    lidar_path = context.perform_substitution(lidar_port)
    actions = []
    if not os.path.exists(esp32_path):
        actions.append(LogInfo(
            msg=f'WARNING: ESP32 serial device is unavailable: {esp32_path}; bridge will retry'
        ))
    if not os.path.exists(lidar_path):
        actions.append(LogInfo(
            msg=f'WARNING: C1 lidar serial device is unavailable: {lidar_path}; driver will retry'
        ))
    if os.path.exists(esp32_path) and os.path.exists(lidar_path):
        if os.path.realpath(esp32_path) == os.path.realpath(lidar_path):
            raise RuntimeError('ESP32 and lidar serial ports must be different')
    return actions


def generate_launch_description():
    esp32_port = LaunchConfiguration('esp32_port')
    lidar_port = LaunchConfiguration('lidar_port')
    laser_frame = LaunchConfiguration('laser_frame')
    base_frame = LaunchConfiguration('base_frame')
    robot_config = PathJoinSubstitution([
        FindPackageShare('pi_esp32_bridge'), 'config', 'robot.yaml'
    ])
    robot_description_path = os.path.join(
        get_package_share_directory('pi_esp32_bridge'),
        'urdf',
        'tote_robot.urdf',
    )
    with open(robot_description_path, encoding='utf-8') as urdf_file:
        robot_description = urdf_file.read()

    lidar_node = Node(
        package='sllidar_ros2',
        executable='sllidar_node',
        name='sllidar_node',
        output='screen',
        respawn=True,
        respawn_delay=2.0,
        parameters=[robot_config, {
            'serial_port': lidar_port,
            'frame_id': laser_frame,
        }],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'esp32_port',
            default_value=ESP32_PORT,
            description='ESP32 USB serial port',
        ),
        DeclareLaunchArgument(
            'lidar_port',
            default_value=LIDAR_PORT,
            description='SLAMTEC C1 USB serial port',
        ),
        DeclareLaunchArgument(
            'laser_frame',
            default_value='laser',
            description='Frame used by LaserScan messages',
        ),
        DeclareLaunchArgument(
            'base_frame',
            default_value='base_link',
            description='Robot base frame used by odometry and lidar TF',
        ),
        DeclareLaunchArgument(
            'laser_x',
            default_value='0.0',
            description='Lidar x offset from base_link in metres',
        ),
        DeclareLaunchArgument(
            'laser_y',
            default_value='0.0',
            description='Lidar y offset from base_link in metres',
        ),
        DeclareLaunchArgument(
            'laser_z',
            default_value='0.0',
            description='Lidar z offset from base_link in metres',
        ),
        DeclareLaunchArgument(
            'laser_yaw',
            default_value='0.0',
            description='Lidar yaw from base_link in radians',
        ),
        OpaqueFunction(
            function=device_preflight,
            args=[esp32_port, lidar_port],
        ),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_description}],
        ),
        Node(
            package='pi_esp32_bridge',
            executable='cmd_vel_usb',
            name='cmd_vel_usb',
            output='screen',
            parameters=[robot_config, {
                'port': esp32_port,
                'base_frame': base_frame,
            }],
        ),
        lidar_node,
        RegisterEventHandler(OnProcessExit(
            target_action=lidar_node,
            on_exit=[LogInfo(
                msg='WARNING: C1 lidar process exited; retrying in 2 seconds while launch is active'
            )],
        )),
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='base_to_legacy_laser_tf',
            output='screen',
            arguments=[
                '--x', LaunchConfiguration('laser_x'),
                '--y', LaunchConfiguration('laser_y'),
                '--z', LaunchConfiguration('laser_z'),
                '--yaw', LaunchConfiguration('laser_yaw'),
                '--pitch', '0.0',
                '--roll', '0.0',
                '--frame-id', base_frame,
                '--child-frame-id', laser_frame,
            ],
        ),
    ])
