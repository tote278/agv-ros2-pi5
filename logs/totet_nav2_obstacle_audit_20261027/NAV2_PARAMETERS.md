# Tham số Nav2 thực đọc ngày 27/10/2026

Nguồn: GetParameters read-only, `live_baseline.json` và `live_parameters.json`. Không param set. BT thực dùng `totet_nav_direct.xml`: replan 1 Hz; expected_planner_frequency=5 chỉ là kỳ vọng kiểm tra thời gian planner.

## controller_server

| Tham số | Giá trị live |
|---|---|
| /bond_disable_heartbeat_timeout | `true` |
| FollowPath.BaseObstacle.class | `"BaseObstacle"` |
| FollowPath.BaseObstacle.scale | `0.02` |
| FollowPath.BaseObstacle.sum_scores | `false` |
| FollowPath.GoalAlign.aggregation_type | `"last"` |
| FollowPath.GoalAlign.class | `"GoalAlign"` |
| FollowPath.GoalAlign.forward_point_distance | `0.1` |
| FollowPath.GoalAlign.scale | `18.0` |
| FollowPath.GoalDist.aggregation_type | `"last"` |
| FollowPath.GoalDist.class | `"GoalDist"` |
| FollowPath.GoalDist.scale | `18.0` |
| FollowPath.Oscillation.class | `"Oscillation"` |
| FollowPath.Oscillation.oscillation_reset_angle | `0.2` |
| FollowPath.Oscillation.oscillation_reset_dist | `0.05` |
| FollowPath.Oscillation.oscillation_reset_time | `-1.0` |
| FollowPath.Oscillation.scale | `1.0` |
| FollowPath.Oscillation.x_only_threshold | `0.05` |
| FollowPath.PathAlign.aggregation_type | `"last"` |
| FollowPath.PathAlign.class | `"PathAlign"` |
| FollowPath.PathAlign.forward_point_distance | `0.1` |
| FollowPath.PathAlign.scale | `24.0` |
| FollowPath.PathDist.aggregation_type | `"last"` |
| FollowPath.PathDist.class | `"PathDist"` |
| FollowPath.PathDist.scale | `24.0` |
| FollowPath.RotateToGoal.class | `"RotateToGoal"` |
| FollowPath.RotateToGoal.lookahead_time | `-1.0` |
| FollowPath.RotateToGoal.scale | `24.0` |
| FollowPath.RotateToGoal.slowing_factor | `4.0` |
| FollowPath.acc_lim_theta | `0.5` |
| FollowPath.acc_lim_x | `0.25` |
| FollowPath.acc_lim_y | `0.0` |
| FollowPath.angular_granularity | `0.025` |
| FollowPath.critics | `["RotateToGoal", "Oscillation", "BaseObstacle", "GoalAlign", "PathAlign", "PathDist", "GoalDist"]` |
| FollowPath.debug_trajectory_details | `true` |
| FollowPath.decel_lim_theta | `-0.6` |
| FollowPath.decel_lim_x | `-0.3` |
| FollowPath.decel_lim_y | `0.0` |
| FollowPath.default_critic_namespaces | `[]` |
| FollowPath.discretize_by_time | `false` |
| FollowPath.forward_prune_distance | `2.0` |
| FollowPath.include_last_point | `true` |
| FollowPath.limit_vel_cmd_in_traj | `false` |
| FollowPath.linear_granularity | `0.025` |
| FollowPath.marker_lifetime | `0.1` |
| FollowPath.max_speed_xy | `0.1` |
| FollowPath.max_vel_theta | `0.3` |
| FollowPath.max_vel_x | `0.1` |
| FollowPath.max_vel_y | `0.0` |
| FollowPath.min_speed_theta | `0.0` |
| FollowPath.min_speed_xy | `0.0` |
| FollowPath.min_vel_x | `0.0` |
| FollowPath.min_vel_y | `0.0` |
| FollowPath.plugin | `"dwb_core::DWBLocalPlanner"` |
| FollowPath.prune_distance | `2.0` |
| FollowPath.prune_plan | `true` |
| FollowPath.publish_cost_grid_pc | `false` |
| FollowPath.publish_evaluation | `true` |
| FollowPath.publish_global_plan | `true` |
| FollowPath.publish_local_plan | `true` |
| FollowPath.publish_trajectories | `true` |
| FollowPath.publish_transformed_plan | `true` |
| FollowPath.short_circuit_trajectory_evaluation | `true` |
| FollowPath.shorten_transformed_plan | `true` |
| FollowPath.sim_time | `1.2` |
| FollowPath.time_granularity | `0.5` |
| FollowPath.trajectory_generator_name | `"dwb_plugins::StandardTrajectoryGenerator"` |
| FollowPath.trans_stopped_velocity | `0.01` |
| FollowPath.transform_tolerance | `0.2` |
| FollowPath.vtheta_samples | `16` |
| FollowPath.vx_samples | `12` |
| FollowPath.vy_samples | `1` |
| FollowPath.xy_goal_tolerance | `0.1` |
| action_server_result_timeout | `10.0` |
| autostart_node | `false` |
| bond_heartbeat_period | `0.1` |
| controller_frequency | `10.0` |
| controller_plugins | `["FollowPath"]` |
| costmap_update_timeout | `0.3` |
| enable_stamped_cmd_vel | `false` |
| failure_tolerance | `0.5` |
| goal_checker.plugin | `"nav2_controller::SimpleGoalChecker"` |
| goal_checker.stateful | `true` |
| goal_checker.symmetric_yaw_tolerance | `false` |
| goal_checker.xy_goal_tolerance | `0.1` |
| goal_checker.yaw_goal_tolerance | `0.7` |
| goal_checker_plugins | `["goal_checker"]` |
| min_theta_velocity_threshold | `0.001` |
| min_x_velocity_threshold | `0.001` |
| min_y_velocity_threshold | `0.001` |
| odom_topic | `"odom"` |
| progress_checker.movement_time_allowance | `15.0` |
| progress_checker.plugin | `"nav2_controller::SimpleProgressChecker"` |
| progress_checker.required_movement_radius | `0.05` |
| progress_checker_plugins | `["progress_checker"]` |
| publish_zero_velocity | `true` |
| speed_limit_topic | `"speed_limit"` |
| start_type_description_service | `true` |
| use_realtime_priority | `false` |
| use_sim_time | `false` |

## planner_server

| Tham số | Giá trị live |
|---|---|
| /bond_disable_heartbeat_timeout | `true` |
| GridBased.allow_unknown | `true` |
| GridBased.plugin | `"nav2_navfn_planner::NavfnPlanner"` |
| GridBased.tolerance | `0.1` |
| GridBased.use_astar | `false` |
| GridBased.use_final_approach_orientation | `false` |
| action_server_result_timeout | `10.0` |
| autostart_node | `false` |
| bond_heartbeat_period | `0.1` |
| costmap_update_timeout | `1.0` |
| expected_planner_frequency | `5.0` |
| planner_plugins | `["GridBased"]` |
| start_type_description_service | `true` |
| use_sim_time | `false` |

## bt_navigator

| Tham số | Giá trị live |
|---|---|
| /bond_disable_heartbeat_timeout | `true` |
| action_server_result_timeout | `900.0` |
| always_reload_bt_xml | `false` |
| autostart_node | `false` |
| bond_heartbeat_period | `0.1` |
| bt_loop_duration | `10` |
| default_cancel_timeout | `20` |
| default_nav_through_poses_bt_xml | `"/opt/ros/jazzy/share/nav2_bt_navigator/behavior_trees/navigate_through_poses_w_replanning_and_recovery.xml"` |
| default_nav_to_pose_bt_xml | `"/home/nhomtote/robot_ws/src/pi_esp32_bridge/config/totet_nav_direct.xml"` |
| default_server_timeout | `20` |
| error_code_names | `["follow_path_error_code", "compute_path_error_code"]` |
| global_frame | `"map"` |
| goal_blackboard_id | `"goal"` |
| goals_blackboard_id | `"goals"` |
| navigate_through_poses.enable_groot_monitoring | `false` |
| navigate_through_poses.groot_server_port | `1669` |
| navigate_through_poses.plugin | `"nav2_bt_navigator::NavigateThroughPosesNavigator"` |
| navigate_to_pose.enable_groot_monitoring | `false` |
| navigate_to_pose.groot_server_port | `1667` |
| navigate_to_pose.plugin | `"nav2_bt_navigator::NavigateToPoseNavigator"` |
| navigators | `["navigate_to_pose", "navigate_through_poses"]` |
| odom_topic | `"/odom"` |
| path_blackboard_id | `"path"` |
| plugin_lib_names | `[]` |
| qos_overrides./tf.subscription.depth | `100` |
| qos_overrides./tf.subscription.durability | `"volatile"` |
| qos_overrides./tf.subscription.history | `"keep_last"` |
| qos_overrides./tf.subscription.reliability | `"reliable"` |
| qos_overrides./tf_static.subscription.depth | `100` |
| qos_overrides./tf_static.subscription.history | `"keep_last"` |
| qos_overrides./tf_static.subscription.reliability | `"reliable"` |
| robot_base_frame | `"base_link"` |
| start_type_description_service | `true` |
| transform_tolerance | `0.1` |
| use_sim_time | `false` |
| wait_for_service_timeout | `1000` |

## local_costmap/local_costmap

| Tham số | Giá trị live |
|---|---|
| /bond_disable_heartbeat_timeout | `true` |
| always_send_full_costmap | `true` |
| autostart_node | `false` |
| bond_heartbeat_period | `0.1` |
| filters | `[]` |
| footprint | `"[[0.07, 0.13], [0.07, -0.13], [-0.07, -0.13], [-0.07, 0.13]]"` |
| footprint_padding | `0.02` |
| global_frame | `"odom"` |
| height | `2` |
| inflation_layer.cost_scaling_factor | `4.0` |
| inflation_layer.enabled | `true` |
| inflation_layer.inflate_around_unknown | `false` |
| inflation_layer.inflate_unknown | `false` |
| inflation_layer.inflation_radius | `0.15` |
| inflation_layer.plugin | `"nav2_costmap_2d::InflationLayer"` |
| initial_transform_timeout | `60.0` |
| lethal_cost_threshold | `100` |
| map_topic | `"/map"` |
| map_vis_z | `0.0` |
| observation_sources | `""` |
| obstacle_layer.combination_method | `1` |
| obstacle_layer.enabled | `true` |
| obstacle_layer.footprint_clearing_enabled | `true` |
| obstacle_layer.max_obstacle_height | `2.0` |
| obstacle_layer.min_obstacle_height | `0.0` |
| obstacle_layer.observation_sources | `"scan"` |
| obstacle_layer.plugin | `"nav2_costmap_2d::ObstacleLayer"` |
| obstacle_layer.scan.clearing | `true` |
| obstacle_layer.scan.data_type | `"LaserScan"` |
| obstacle_layer.scan.expected_update_rate | `0.0` |
| obstacle_layer.scan.inf_is_valid | `false` |
| obstacle_layer.scan.marking | `true` |
| obstacle_layer.scan.max_obstacle_height | `0.5` |
| obstacle_layer.scan.min_obstacle_height | `0.0` |
| obstacle_layer.scan.observation_persistence | `0.0` |
| obstacle_layer.scan.obstacle_max_range | `2.5` |
| obstacle_layer.scan.obstacle_min_range | `0.05` |
| obstacle_layer.scan.raytrace_max_range | `3.0` |
| obstacle_layer.scan.raytrace_min_range | `0.05` |
| obstacle_layer.scan.sensor_frame | `""` |
| obstacle_layer.scan.topic | `"/scan"` |
| origin_x | `0.0` |
| origin_y | `0.0` |
| plugins | `["obstacle_layer", "inflation_layer"]` |
| publish_frequency | `2.0` |
| resolution | `0.05` |
| robot_base_frame | `"base_link"` |
| robot_radius | `0.1` |
| rolling_window | `true` |
| start_type_description_service | `true` |
| track_unknown_space | `false` |
| transform_tolerance | `0.3` |
| trinary_costmap | `true` |
| unknown_cost_value | `255` |
| update_frequency | `5.0` |
| use_maximum | `false` |
| use_sim_time | `false` |
| width | `2` |

## global_costmap/global_costmap

| Tham số | Giá trị live |
|---|---|
| /bond_disable_heartbeat_timeout | `true` |
| always_send_full_costmap | `true` |
| autostart_node | `false` |
| bond_heartbeat_period | `0.1` |
| filters | `[]` |
| footprint | `"[[0.07, 0.13], [0.07, -0.13], [-0.07, -0.13], [-0.07, 0.13]]"` |
| footprint_padding | `0.02` |
| global_frame | `"map"` |
| height | `5` |
| inflation_layer.cost_scaling_factor | `4.0` |
| inflation_layer.enabled | `true` |
| inflation_layer.inflate_around_unknown | `false` |
| inflation_layer.inflate_unknown | `false` |
| inflation_layer.inflation_radius | `0.15` |
| inflation_layer.plugin | `"nav2_costmap_2d::InflationLayer"` |
| initial_transform_timeout | `60.0` |
| lethal_cost_threshold | `100` |
| map_topic | `"/map"` |
| map_vis_z | `0.0` |
| observation_sources | `""` |
| obstacle_layer.combination_method | `1` |
| obstacle_layer.enabled | `true` |
| obstacle_layer.footprint_clearing_enabled | `true` |
| obstacle_layer.max_obstacle_height | `2.0` |
| obstacle_layer.min_obstacle_height | `0.0` |
| obstacle_layer.observation_sources | `"scan"` |
| obstacle_layer.plugin | `"nav2_costmap_2d::ObstacleLayer"` |
| obstacle_layer.scan.clearing | `true` |
| obstacle_layer.scan.data_type | `"LaserScan"` |
| obstacle_layer.scan.expected_update_rate | `0.0` |
| obstacle_layer.scan.inf_is_valid | `false` |
| obstacle_layer.scan.marking | `true` |
| obstacle_layer.scan.max_obstacle_height | `0.5` |
| obstacle_layer.scan.min_obstacle_height | `0.0` |
| obstacle_layer.scan.observation_persistence | `0.0` |
| obstacle_layer.scan.obstacle_max_range | `2.5` |
| obstacle_layer.scan.obstacle_min_range | `0.05` |
| obstacle_layer.scan.raytrace_max_range | `3.0` |
| obstacle_layer.scan.raytrace_min_range | `0.05` |
| obstacle_layer.scan.sensor_frame | `""` |
| obstacle_layer.scan.topic | `"/scan"` |
| origin_x | `0.0` |
| origin_y | `0.0` |
| plugins | `["static_layer", "obstacle_layer", "inflation_layer"]` |
| publish_frequency | `1.0` |
| resolution | `0.05` |
| robot_base_frame | `"base_link"` |
| robot_radius | `0.1` |
| rolling_window | `false` |
| start_type_description_service | `true` |
| static_layer.enabled | `true` |
| static_layer.footprint_clearing_enabled | `false` |
| static_layer.map_subscribe_transient_local | `true` |
| static_layer.map_topic | `""` |
| static_layer.plugin | `"nav2_costmap_2d::StaticLayer"` |
| static_layer.subscribe_to_updates | `false` |
| static_layer.transform_tolerance | `0.0` |
| track_unknown_space | `true` |
| transform_tolerance | `0.3` |
| trinary_costmap | `true` |
| unknown_cost_value | `255` |
| update_frequency | `1.0` |
| use_maximum | `false` |
| use_sim_time | `false` |
| width | `5` |

## velocity_smoother

| Tham số | Giá trị live |
|---|---|
| /bond_disable_heartbeat_timeout | `true` |
| autostart_node | `false` |
| bond_heartbeat_period | `0.1` |
| deadband_velocity | `[0.0, 0.0, 0.0]` |
| enable_stamped_cmd_vel | `false` |
| feedback | `"OPEN_LOOP"` |
| max_accel | `[0.25, 0.0, 0.5]` |
| max_decel | `[-0.3, 0.0, -0.6]` |
| max_velocity | `[0.1, 0.0, 0.3]` |
| min_velocity | `[-0.08, 0.0, -0.3]` |
| odom_duration | `0.1` |
| odom_topic | `"/odom"` |
| scale_velocities | `false` |
| smoothing_frequency | `20.0` |
| stamp_smoothed_velocity_with_smoothing_time | `false` |
| start_type_description_service | `true` |
| use_realtime_priority | `false` |
| use_sim_time | `false` |
| velocity_timeout | `0.5` |

## map_server

| Tham số | Giá trị live |
|---|---|
| /bond_disable_heartbeat_timeout | `true` |
| autostart_node | `false` |
| bond_heartbeat_period | `0.1` |
| frame_id | `"map"` |
| start_type_description_service | `true` |
| topic_name | `"map"` |
| use_sim_time | `false` |
| yaml_filename | `"/home/nhomtote/robot_ws/maps/final_navigation/totet_ekf_test_20261023_081441.yaml"` |

## amcl

| Tham số | Giá trị live |
|---|---|
| /bond_disable_heartbeat_timeout | `true` |
| alpha1 | `0.2` |
| alpha2 | `0.2` |
| alpha3 | `0.2` |
| alpha4 | `0.2` |
| alpha5 | `0.2` |
| always_reset_initial_pose | `false` |
| autostart_node | `false` |
| base_frame_id | `"base_link"` |
| beam_skip_distance | `0.5` |
| beam_skip_error_threshold | `0.9` |
| beam_skip_threshold | `0.3` |
| bond_heartbeat_period | `0.1` |
| do_beamskip | `false` |
| first_map_only | `false` |
| freespace_downsampling | `false` |
| global_frame_id | `"map"` |
| initial_pose.x | `0.0` |
| initial_pose.y | `0.0` |
| initial_pose.yaw | `0.0` |
| initial_pose.z | `0.0` |
| lambda_short | `0.1` |
| laser_likelihood_max_dist | `2.0` |
| laser_max_range | `100.0` |
| laser_min_range | `-1.0` |
| laser_model_type | `"likelihood_field"` |
| map_topic | `"map"` |
| max_beams | `60` |
| max_particles | `1200` |
| min_particles | `300` |
| odom_frame_id | `"odom"` |
| pf_err | `0.05` |
| pf_z | `0.99` |
| qos_overrides./tf.publisher.depth | `100` |
| qos_overrides./tf.publisher.durability | `"volatile"` |
| qos_overrides./tf.publisher.history | `"keep_last"` |
| qos_overrides./tf.publisher.reliability | `"reliable"` |
| qos_overrides./tf.subscription.depth | `100` |
| qos_overrides./tf.subscription.durability | `"volatile"` |
| qos_overrides./tf.subscription.history | `"keep_last"` |
| qos_overrides./tf.subscription.reliability | `"reliable"` |
| qos_overrides./tf_static.subscription.depth | `100` |
| qos_overrides./tf_static.subscription.history | `"keep_last"` |
| qos_overrides./tf_static.subscription.reliability | `"reliable"` |
| recovery_alpha_fast | `0.0` |
| recovery_alpha_slow | `0.0` |
| resample_interval | `1` |
| robot_model_type | `"nav2_amcl::DifferentialMotionModel"` |
| save_pose_rate | `0.5` |
| scan_topic | `"/scan"` |
| set_initial_pose | `false` |
| sigma_hit | `0.2` |
| start_type_description_service | `true` |
| tf_broadcast | `true` |
| transform_tolerance | `0.5` |
| update_min_a | `0.1` |
| update_min_d | `0.05` |
| use_sim_time | `false` |
| z_hit | `0.5` |
| z_max | `0.05` |
| z_rand | `0.5` |
| z_short | `0.05` |

## Diễn giải giới hạn

- DWB 10 Hz, sim_time 1,2 s: ở 0,10 m/s chân trời tịnh tiến tối đa khoảng 0,12 m, không chứng minh tuning sai.
- Goal checker xy=0,10 m, yaw=0,70 rad (~40,1°); không đồng nghĩa nghiệm thu hướng 15°.
- 12 × 16 mẫu vận tốc không phải chứng minh quỹ đạo đã thực thi. Không có recorded DWB evaluation của lượt chạy để chấm critic.
- Không sửa planner/controller, footprint, inflation hoặc timeout.
