#line 1 "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/robot_config.h"
#pragma once

// Motor outputs are available to the checksummed ROS runtime, but setup()
// always initializes both bridges to zero and movement still requires a fresh
// command. The independent command watchdog returns them to zero after 500 ms.
#define ROBOT_ENABLE_MOTORS 1
#define ROBOT_ENABLE_ENCODERS 1
#define ROBOT_ENABLE_ULTRASONIC 1

// USB Serial remains the Pi transport. Enable only after confirming that
// GPIO16/17 have no remaining Pi-UART wires. Override at compile time.
#ifndef ROBOT_ENABLE_BNO055
#define ROBOT_ENABLE_BNO055 1
#endif
constexpr int BNO055_RX_PIN = 16;  // BNO SDA/TX -> ESP RX
constexpr int BNO055_TX_PIN = 17;  // BNO SCL/RX <- ESP TX

constexpr float WHEEL_RADIUS_M = 0.034f;
constexpr float WHEEL_SEPARATION_M = 0.218f;
// Counts per wheel revolution with interrupts on both edges of encoder A.
constexpr float LEFT_COUNTS_PER_REV = 747.8f;
constexpr float RIGHT_COUNTS_PER_REV = 749.2f;

constexpr float MAX_LINEAR_MPS = 0.60f;
constexpr float MAX_ANGULAR_RADPS = 5.0f;
constexpr float MAX_WHEEL_RPM = 180.0f;
constexpr float MOTOR_KP = 0.90f;
constexpr float MOTOR_KI = 0.35f;
constexpr float MOTOR_KD = 0.00f;
// Temporary real-mapping motor policy. A moving wheel is always driven in
// this proven range; a stopped wheel is always written as zero.
constexpr int PWM_MIN_ACTIVE = 110;
constexpr int PWM_DEFAULT = 120;
constexpr int PWM_MAX_MAPPING = 140;
constexpr uint32_t PWM_FREQUENCY_HZ = 1000;
constexpr uint8_t PWM_RESOLUTION_BITS = 8;
// Candidate command envelope. Physical speed remains unverified/open-loop.
constexpr float MAPPING_MAX_LINEAR_MPS = 0.20f;
constexpr float MAPPING_MAX_REVERSE_MPS = 0.08f;
constexpr float MAPPING_COMMAND_WHEEL_SCALE_MPS = 0.20f;
constexpr float MAPPING_PWM_RISE_PER_SECOND = 20.0f;
constexpr uint32_t MAPPING_REVERSAL_ZERO_MS = 100;
constexpr float MAPPING_MAX_ANGULAR_RADPS = 0.30f;

// Physically verified motor wiring.
constexpr int RIGHT_PWM_PIN = 25;
constexpr int RIGHT_IN1_PIN = 26;
constexpr int RIGHT_IN2_PIN = 27;
constexpr int LEFT_PWM_PIN = 14;
constexpr int LEFT_IN1_PIN = 18;
constexpr int LEFT_IN2_PIN = 19;

// GPIO 34-39 have no internal pull-up on classic ESP32.
constexpr int LEFT_ENCODER_A_PIN = 34;
constexpr int LEFT_ENCODER_B_PIN = 35;
constexpr int RIGHT_ENCODER_A_PIN = 32;
constexpr int RIGHT_ENCODER_B_PIN = 33;
// Positive normalized wheel velocity is physical-forward. Both L298N bridges
// use LOW/HIGH for forward on the verified wiring, hence -1 here because
// setMotor() uses HIGH/LOW for a positive signed PWM after applying this sign.
constexpr int LEFT_MOTOR_SIGN = -1;
constexpr int RIGHT_MOTOR_SIGN = -1;
constexpr int LEFT_ENCODER_SIGN = 1;
constexpr int RIGHT_ENCODER_SIGN = 1;
// Preserve raw telemetry polarity for ROS (+1 left, -1 right), but normalize
// feedback locally so the right PID compares positive target to positive
// physical-forward speed.
constexpr int LEFT_CONTROL_ENCODER_SIGN = 1;
constexpr int RIGHT_CONTROL_ENCODER_SIGN = -1;

// HC-SR04 echo must be level-shifted to 3.3 V. Negative pins disable a sensor.
constexpr int ULTRASONIC_LEFT_TRIG_PIN = 13;
constexpr int ULTRASONIC_LEFT_ECHO_PIN = 36;
constexpr int ULTRASONIC_CENTER_TRIG_PIN = 21;
constexpr int ULTRASONIC_CENTER_ECHO_PIN = 39;
constexpr int ULTRASONIC_RIGHT_TRIG_PIN = 22;
constexpr int ULTRASONIC_RIGHT_ECHO_PIN = 23;

constexpr unsigned long COMMAND_TIMEOUT_MS = 500;
constexpr unsigned long CONTROL_PERIOD_MS = 20;
constexpr unsigned long TELEMETRY_PERIOD_MS = 50;
constexpr unsigned long ULTRASONIC_PERIOD_MS = 60;
constexpr unsigned long ULTRASONIC_TIMEOUT_US = 25000;
// Candidate only: maximum age of the actual completed measurement, not TEL.
constexpr uint32_t ULTRASONIC_MAX_AGE_MS = 400;
