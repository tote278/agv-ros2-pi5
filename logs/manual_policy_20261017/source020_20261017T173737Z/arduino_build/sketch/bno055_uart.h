#line 1 "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/bno055_uart.h"
#pragma once
#include <Arduino.h>

// Bosch BST-BNO055-DS000-18: UART 115200 8N1, AA read/write,
// BB read response, EE acknowledgement. All waits are elapsed-time states.
class Bno055Uart {
 public:
  void begin(int rx, int tx) {
    Serial2.begin(115200, SERIAL_8N1, rx, tx);
    due_ = millis() + 700;  // Sensor boot; motor loop continues meanwhile.
  }
  void poll(uint32_t now) {
    if (pending_) {
      for (uint8_t budget = 0; budget < 64 && Serial2.available(); ++budget) {
        const uint8_t byte = Serial2.read();
        if (used_ == 0 && byte != 0xBB && byte != 0xEE) continue;
        response_[used_++] = byte;
        if (used_ == 2) {
          if (response_[0] == 0xEE) {
            if (write_ && byte == 1) complete(now);
            else fail(now, byte);
            return;
          }
          if (write_ || byte != expected_) { fail(now, 0xE1); return; }
        }
        if (used_ >= 2 && used_ == expected_ + 2) { complete(now); return; }
      }
      if (now - sent_ > 60) fail(now, 0xE2);
      return;
    }
    if (static_cast<int32_t>(now - due_) < 0) return;
    // Bounded drain: late bytes from a failed transaction are never reused.
    for (uint8_t n = 0; n < 64 && Serial2.available(); ++n) Serial2.read();
    switch (step_) {
      case 0: request(now, false, 0x00, 1); break;       // CHIP_ID
      case 1: request(now, true, 0x3D, 0); break;        // CONFIGMODE
      case 2: request(now, true, 0x07, 0); break;        // page 0
      case 3: request(now, true, 0x3B, 0); break;        // m/s2 + dps
      case 4: request(now, true, 0x41, 0x24); break;     // board axes unchanged
      case 5: request(now, true, 0x42, 0); break;
      case 6: request(now, true, 0x3D, 0x08); break;     // IMUPLUS, no magnetometer
      case 7: request(now, false, 0x3B, 3); break;       // verify units/mode
      // One bulk read per 50 ms. Health is deliberately sampled only at 1 Hz
      // to keep the clone module below its UART command-rate limit.
      case 8: cycle_ = now; request(now, false, 0x08, 40); break;
      case 9: request(now, false, 0x35, 6); break;        // CALIB_STAT..SYS_ERR
    }
  }
  void telemetry(uint32_t now) {
    if (now - last_tx_ < 50) return;
    last_tx_ = now;
    const uint32_t age = sampled_ ? now - sampled_ : UINT32_MAX;
    const bool valid = valid_ && age <= 150;
    // Raw int16 register units: gyro 16 LSB/dps, accel 100 LSB/(m/s2),
    // quaternion 16384 LSB/unit; quaternion fields are ordered x,y,z,w.
    char payload[220];
    const int n = snprintf(payload, sizeof(payload),
      "R1,IMU,%u,%lu,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%u,%u,%u,%u,%u,%u,%lu,%u,%u,%u,%u,%u",
      sequence_++, static_cast<unsigned long>(sampled_),
      gyro_[0], gyro_[1], gyro_[2], accel_[0], accel_[1], accel_[2],
      quat_[1], quat_[2], quat_[3], quat_[0], (calibration_ >> 6) & 3,
      (calibration_ >> 4) & 3, (calibration_ >> 2) & 3, calibration_ & 3,
      present_, valid,
      static_cast<unsigned long>(age), status_, system_error_,
      transport_error_, failed_step_, chip_id_);
    if (n <= 0 || n >= static_cast<int>(sizeof(payload))) return;
    uint8_t sum = 0;
    for (int i = 0; i < n; ++i) sum ^= payload[i];
    char packet[230];
    const int length = snprintf(packet, sizeof(packet), "$%s*%02X\n", payload, sum);
    // Never wait for USB TX room. TEL is emitted first by the main loop.
    if (Serial.availableForWrite() >= length) Serial.write(
      reinterpret_cast<const uint8_t*>(packet), length);
  }
 private:
  void request(uint32_t now, bool write, uint8_t reg, uint8_t value) {
    uint8_t command[] = {0xAA, static_cast<uint8_t>(write ? 0 : 1), reg,
                         static_cast<uint8_t>(write ? 1 : value), value};
    const size_t length = write ? 5 : 4;
    if (Serial2.availableForWrite() < static_cast<int>(length)) {
      fail(now, 0xE3); return;
    }
    used_ = 0; expected_ = write ? 0 : value; write_ = write;
    sent_ = now; pending_ = true;
    Serial2.write(command, length);
  }
  int16_t word(uint8_t offset) const {
    return static_cast<int16_t>(response_[offset + 2] |
                               (response_[offset + 3] << 8));
  }
  void fail(uint32_t now, uint8_t error) {
    pending_ = false; valid_ = false;
    transport_error_ = error; failed_step_ = step_;
    // Runtime read errors can be transient on clone modules. Retry a bounded
    // number of times without imposing the full one-second initialization gap.
    if (step_ >= 8 && present_ && runtime_failures_ < 10) {
      ++runtime_failures_; step_ = 8; due_ = now + 50; return;
    }
    runtime_failures_ = 0; present_ = false; step_ = 0; due_ = now + 1000;
  }
  void complete(uint32_t now) {
    pending_ = false; due_ = now + 5;
    if (step_ == 0) {
      chip_id_ = response_[2];
      if (chip_id_ != 0xA0) { fail(now, 0xE0); return; }
      present_ = true;
    }
    if (step_ == 1) due_ = now + 25;
    if (step_ == 6) due_ = now + 30;
    if (step_ == 7 && (response_[2] != 0 || response_[4] != 8)) {
      fail(now, 0xE4); return;
    }
    if (step_ == 8) {
      for (uint8_t i = 0; i < 3; ++i) {
        accel_[i] = word(i * 2); gyro_[i] = word(12 + i * 2);
      }
      for (uint8_t i = 0; i < 4; ++i) quat_[i] = word(24 + i * 2);
      pending_sample_ = now;
      sampled_ = pending_sample_;
      valid_ = (status_ == 5 && system_error_ == 0);
      if (last_status_ == 0) {
        step_ = 9; due_ = now + 5; return;
      }
      runtime_failures_ = 0; transport_error_ = 0; failed_step_ = 255;
      step_ = 8; due_ = cycle_ + 50; return;
    }
    if (step_ == 9) {
      calibration_ = response_[2]; status_ = response_[6]; system_error_ = response_[7];
      valid_ = (status_ == 5 && system_error_ == 0);
      sampled_ = pending_sample_;
      last_status_ = now;
      runtime_failures_ = 0; transport_error_ = 0; failed_step_ = 255;
      step_ = 8; due_ = cycle_ + 50; return;
    }
    ++step_;
  }
  uint8_t step_ = 0, expected_ = 0, used_ = 0;
  uint8_t response_[42] = {};
  bool pending_ = false, write_ = false, present_ = false, valid_ = false;
  uint32_t due_ = 0, sent_ = 0, cycle_ = 0, sampled_ = 0, pending_sample_ = 0;
  uint32_t last_tx_ = 0, last_status_ = 0;
  uint16_t sequence_ = 0;
  uint8_t calibration_ = 0, status_ = 0, system_error_ = 0, chip_id_ = 0;
  uint8_t transport_error_ = 0, failed_step_ = 255, runtime_failures_ = 0;
  int16_t gyro_[3] = {}, accel_[3] = {}, quat_[4] = {};
};
