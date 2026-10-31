#line 1 "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/ultrasonic_driver.h"
#pragma once
#include <Arduino.h>

// Three staggered sensors; ECHO captured by GPIO IRQ, never pulseIn()/delay().
// All shared IRQ data are protected on both ESP32 cores. No motor policy here.
class UltrasonicDriver {
 public:
  enum Result : uint8_t { UNAVAILABLE=0, VALID=1, INVALID=2, TIMEOUT=3, STALE=4 };
  struct Reading { float mm; Result result; uint32_t ageMs; };
  UltrasonicDriver(const int* trig, const int* echo, uint32_t gapMs,
                   uint32_t timeoutUs, uint32_t maxAgeMs)
      : gapMs_(gapMs), timeoutUs_(timeoutUs), maxAgeMs_(maxAgeMs) {
    for (uint8_t i=0; i<3; ++i) { trig_[i]=trig[i]; echo_[i]=echo[i]; }
  }
  void begin() {
    for (uint8_t i=0; i<3; ++i) {
      pinMode(trig_[i], OUTPUT); digitalWrite(trig_[i], LOW);
      pinMode(echo_[i], INPUT);
    }
    lastEndMs_=millis();
  }
  void IRAM_ATTR edge(uint8_t channel, bool high, uint32_t nowUs) {
    portENTER_CRITICAL_ISR(&mux_);
    if (armed_ && channel==index_ && !done_ &&
        uint32_t(nowUs-listenUs_) <= timeoutUs_) {
      if (high) {
        if (rose_) bad_=true;
        else { rose_=true; riseUs_=nowUs; }
      } else if (rose_) {
        widthUs_=uint32_t(nowUs-riseUs_); endUs_=nowUs; done_=true;
      } else { bad_=true; endUs_=nowUs; done_=true; }
    }
    portEXIT_CRITICAL_ISR(&mux_);
  }
  void poll() {
    const uint32_t nowMs=millis(), nowUs=micros();
    if (state_==IDLE) {
      if (uint32_t(nowMs-lastEndMs_) < gapMs_) return;
      // Stuck-high before TRIG is not an apparently clear/long distance.
      if (digitalRead(echo_[index_])==HIGH) {
        finish(INVALID, -1.f, nowMs); return;
      }
      digitalWrite(trig_[index_], HIGH); triggerUs_=nowUs;
      state_=HIGH_TRIGGER; return;
    }
    if (state_==HIGH_TRIGGER) {
      if (uint32_t(nowUs-triggerUs_) < 10) return;
      portENTER_CRITICAL(&mux_);
      listenUs_=nowUs; rose_=done_=bad_=false; armed_=true;
      portEXIT_CRITICAL(&mux_);
      digitalWrite(trig_[index_], LOW); state_=WAIT_ECHO; return;
    }
    bool done, bad; uint32_t width, end;
    portENTER_CRITICAL(&mux_);
    done=done_; bad=bad_; width=widthUs_; end=endUs_;
    portEXIT_CRITICAL(&mux_);
    if (done) {
      // Preserve capture time even if UART/BNO work delays the main loop.
      const uint32_t age=(uint32_t(nowUs-end)+999)/1000;
      const bool valid=!bad && width>0 && width<=timeoutUs_;
      finish(valid ? VALID : INVALID, valid ? width*.1715f : -1.f,
             nowMs-age);
    } else if (uint32_t(nowUs-listenUs_) >= timeoutUs_) {
      finish(TIMEOUT, -1.f, nowMs);
    }
  }
  Reading reading(uint8_t i, uint32_t nowMs) const {
    const Sample& s=samples_[i];
    if (!s.seen) return {-1.f, UNAVAILABLE, UINT32_MAX};
    const uint32_t age=nowMs-s.atMs;
    if (age>maxAgeMs_) return {-1.f, STALE, age};
    return {s.result==VALID ? s.mm : -1.f, s.result, age};
  }
 private:
  enum State : uint8_t { IDLE, HIGH_TRIGGER, WAIT_ECHO };
  struct Sample { float mm=-1.f; uint32_t atMs=0;
                  Result result=UNAVAILABLE; bool seen=false; };
  void finish(Result result, float mm, uint32_t atMs) {
    portENTER_CRITICAL(&mux_); armed_=false; portEXIT_CRITICAL(&mux_);
    samples_[index_]={mm, atMs, result, true};
    digitalWrite(trig_[index_], LOW);
    portENTER_CRITICAL(&mux_); index_=(index_+1)%3; portEXIT_CRITICAL(&mux_);
    state_=IDLE; lastEndMs_=millis();
  }
  int trig_[3], echo_[3]; Sample samples_[3];
  const uint32_t gapMs_, timeoutUs_, maxAgeMs_;
  State state_=IDLE; uint32_t triggerUs_=0, lastEndMs_=0;
  portMUX_TYPE mux_=portMUX_INITIALIZER_UNLOCKED;
  volatile uint8_t index_=0;
  volatile bool armed_=false, rose_=false, done_=false, bad_=false;
  volatile uint32_t listenUs_=0, riseUs_=0, widthUs_=0, endUs_=0;
};
