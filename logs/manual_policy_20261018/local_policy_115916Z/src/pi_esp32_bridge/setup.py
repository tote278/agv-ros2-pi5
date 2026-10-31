from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'pi_esp32_bridge'

setup(
    name=package_name,
    version='0.0.1',

    packages=find_packages(
        exclude=['test']
    ),

    data_files=[
        (
            'share/ament_index/resource_index/packages',
            ['resource/' + package_name]
        ),
        (
            'share/' + package_name,
            ['package.xml']
        ),
        (
            os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')
        ),
        (
            os.path.join('share', package_name, 'config'),
            glob('config/*.yaml')
        ),
        (
            os.path.join('share', package_name, 'urdf'),
            glob('urdf/*.urdf')
        ),
        (
            os.path.join('share', package_name, 'doc'),
            ['USB_SERIAL_ROS2.md', 'ROBOT_PARAMETERS.md']
        ),
    ],

    install_requires=[
        'setuptools'
    ],

    zip_safe=True,

    maintainer='nhomtote',
    maintainer_email='nhomtote@todo.todo',

    description='ROS 2 serial bridge between Raspberry Pi 5 and ESP32',

    license='MIT',

    entry_points={
        'console_scripts': [
            'cmd_vel_uart = pi_esp32_bridge.cmd_vel_uart:main',
            'cmd_vel_usb = pi_esp32_bridge.cmd_vel_usb:main',
            'serial_console = pi_esp32_bridge.serial_console:main',
        ],
    },
)
