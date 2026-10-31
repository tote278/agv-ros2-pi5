# Robot parameters and safety state

## Raspberry Pi runtime parameters

ROS-side drivetrain, odometry, frame, watchdog, and C1 settings are centralized
in `config/robot.yaml`. Live device identification on 2026-09-23 confirmed
`/dev/ttyUSB0` for the ESP32 and `/dev/ttyUSB1` for the C1.

Current values:

| Parameter | Value | Status |
| --- | ---: | --- |
| Wheel radius | 0.034 m | Official current odometry value |
| Wheel separation | 0.218 m | Official current odometry value |
| Left encoder CPR | 747.8 | Measured current value: 7478 counts / 10 output-wheel revolutions |
| Right encoder CPR | 749.2 | Measured current value: 7492 counts / 10 output-wheel revolutions |
| Left raw forward sign | Positive (`left_sign = +1`) | Physically measured |
| Right raw forward sign | Negative (`right_sign = -1`) | Physically measured |
| ESP32 serial rate | 115200 baud | Verified |
| Pi command timeout | 0.5 s | Verified zero command is sent on timeout |
| C1 serial rate | 460800 baud | Verified, Standard mode at about 10 Hz |
| Odometry frames | `odom` -> `base_link` | Verified |
| Lidar frame | `laser` | Verified |

The static `base_link` -> `laser` transform defaults to zero translation and
rotation. Measure the installed sensor pose and pass `laser_x`, `laser_y`,
`laser_z`, and `laser_yaw` to `robot.launch.py` before mapping or navigation.

`urdf/tote_robot.urdf` supplies `base_link`, `laser_link`, and fixed wheel
placeholder frames through `robot_state_publisher`. The scan retains its
existing `laser` frame, published as a configurable fixed transform from
`base_link`, so existing consumers remain compatible. The `laser_link` joint is
currently zero-offset; update both the URDF joint and launch transform together
when the physical lidar pose is measured.

## ESP32 compile-time parameters

Hardware pin assignments, motor limits, PID gains, the independent 500 ms
watchdog, and feature-enable switches are centralized in
`~/esp32_robot/robot_config.h`:

| Parameter | Value |
| --- | ---: |
| Max linear speed | 0.60 m/s |
| Max angular speed | 5.0 rad/s |
| Max wheel speed | 180 RPM |
| Motor KP / KI / KD | 0.90 / 0.35 / 0.00 |
| PWM limit / deadband | 255 / 35 |
| ESP32 command timeout | 500 ms |

`ROBOT_ENABLE_ENCODERS` is enabled after live R1 telemetry proved that the
previous image reported feature bitmap `000` and could not produce encoder
counts. `ROBOT_ENABLE_MOTORS` and `ROBOT_ENABLE_ULTRASONIC` remain disabled.

The former CPR value `193.5` is retained here as historical data only. It was
an early provisional value and is superseded for current firmware telemetry
and ROS odometry by the independently measured left/right values `747.8` and
`749.2`. The value `1495` is also not used by the current odometry.

## Nav2 readiness gates

The base interfaces exist: `/scan`, `/odom`, `/tf`, `/tf_static`, and a
`geometry_msgs/msg/Twist` subscription on `/cmd_vel`. The full transform path is
`odom` -> `base_link` -> `laser`.

Before real SLAM/Nav2 operation:

1. Measure and set the lidar mounting transform.
2. Verify wheel geometry and encoder CPR with physical tests.
3. Enable and validate encoders before trusting odometry.
4. Validate motor pins/directions with the wheels safely raised before enabling motors.
5. Install/configure Nav2 and SLAM packages; they are not currently installed.
6. Create the robot footprint, motion limits, costmap, controller, localization,
   and map configuration.
