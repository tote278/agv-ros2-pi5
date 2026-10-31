#line 1 "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/mapping_drive.h"
#pragma once
// Bounded COMMAND shaping only. Open-loop duty is not calibrated physical velocity.
#include <math.h>
#include <stdint.h>
struct MappingWheels {float left=0.f, right=0.f;};
inline bool mappingWheels(float v, float w, MappingWheels& out) {
  out = {};
  if (!isfinite(v) || !isfinite(w) || v < -MAPPING_MAX_REVERSE_MPS ||
      v > MAPPING_MAX_LINEAR_MPS || fabsf(w) > MAPPING_MAX_ANGULAR_RADPS) return false;
  // Differential-drive kinematics; no encoder feedback or calibration changes.
  out.left = v - w * WHEEL_SEPARATION_M * .5f;
  out.right = v + w * WHEEL_SEPARATION_M * .5f;
  const float scale = fmaxf(1.f, fmaxf(fabsf(out.left),fabsf(out.right)) / MAPPING_COMMAND_WHEEL_SCALE_MPS);
  out.left /= scale; out.right /= scale; // preserve ratio when wheel command saturates
  return true;
}
struct MappingDuty {
  float duty=0.f;
  int direction=0;
  uint32_t zeroSince=0, lastUpdate=0;
  void stop(uint32_t now) {
    if (duty > 0.f) zeroSince=now;
    duty=0.f; lastUpdate=now;
  }
  int apply(int requested, uint32_t now) {
    if (!requested) { stop(now); return 0; }
    const int sign=requested>0 ? 1 : -1;
    if (direction && direction!=sign) {
      if (duty>0.f) { stop(now); return 0; }
      if (uint32_t(now-zeroSince) < MAPPING_REVERSAL_ZERO_MS) { lastUpdate=now; return 0; }
    }
    const float target=fminf(float(PWM_MAX_MAPPING),fmaxf(float(PWM_MIN_ACTIVE),float(abs(requested))));
    if (!duty) duty=PWM_MIN_ACTIVE; // hardware starting floor, NOT a physical acceleration guarantee
    else if (target<=duty) duty=target; // decrease/STOP never delayed by upward slew
    else duty=fminf(target,duty+MAPPING_PWM_RISE_PER_SECOND*fminf(float(uint32_t(now-lastUpdate)),100.f)/1000.f);
    direction=sign;lastUpdate=now;
    return sign*int(lroundf(duty));
  }
};
