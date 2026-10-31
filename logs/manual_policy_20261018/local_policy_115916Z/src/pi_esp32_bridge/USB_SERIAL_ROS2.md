# ROS 2 USB serial adapter

The checksummed protocol adapter is `pi_esp32_bridge.cmd_vel_usb`. It reuses
the package's `/cmd_vel` subscription, watchdog, wheel odometry, and TF code,
while replacing the legacy unframed UART messages with the R1 codec.

Build and launch:

```bash
cd ~/robot_ws
source /opt/ros/jazzy/setup.bash
colcon build --packages-select pi_esp32_bridge --symlink-install
source install/setup.bash
export ROS_DOMAIN_ID=7
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ros2 launch pi_esp32_bridge usb_serial_bridge.launch.py
```

For a standalone protocol check (no ROS graph required after sourcing), run:

```bash
ros2 run pi_esp32_bridge serial_console --port \
  /dev/ttyUSB0 ping
```

The integrated launch follows the live verified assignment: ESP32 on
`/dev/ttyUSB0`, C1 on `/dev/ttyUSB1`. It starts:

- the ESP32 bridge at 115200 baud
- the C1 lidar at 460800 baud
- a configurable `base_link` -> `laser` static transform

The default transform is co-located and aligned. Supply measured mounting
offsets when known, for example:

```bash
ros2 launch pi_esp32_bridge robot.launch.py \
  laser_x:=0.05 laser_y:=0.0 laser_z:=0.12 laser_yaw:=0.0
```

Published topics include:

- `/wheel_rpm_left`, `/wheel_rpm_right`
- `/ultrasonic_left`, `/ultrasonic_center`, `/ultrasonic_right` (millimetres)
- `/esp32_safety`
- `/odom` and the `odom` → `base_link` transform

Velocity input is `/cmd_vel`. The Pi watchdog sends a stop after 0.5 seconds,
and the independent ESP32 watchdog also stops output after 0.5 seconds.

Runtime drivetrain and lidar parameters are in `config/robot.yaml`. Firmware
PID, limits, hardware switches, and remaining validation gates are documented
in `ROBOT_PARAMETERS.md`.

Current encoder calibration uses independently measured output-wheel values:
left `747.8` counts/revolution with positive raw forward direction, and right
`749.2` counts/revolution with negative raw forward direction. The historical
provisional `193.5` CPR value is superseded and must not be used for current
odometry.

The existing `pi_esp32_bridge.launch.py` and `cmd_vel_uart` entry point retain
the earlier unchecksummed protocol for rollback. Use
`usb_serial_bridge.launch.py` for the ESP32 alone or `robot.launch.py` for the
integrated robot with the new `esp32_robot` firmware.
