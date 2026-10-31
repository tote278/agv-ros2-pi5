#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string>
#include <vector>
#include <tuple>
#define IRAM_ATTR
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define CHANGE 2
#define SERIAL_8N1 0
using portMUX_TYPE=int;
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(p) (++*(p))
#define portEXIT_CRITICAL(p) (--*(p))
#define portENTER_CRITICAL_ISR(p) (++*(p))
#define portEXIT_CRITICAL_ISR(p) (--*(p))
inline uint64_t mockUs=0;
inline int gpio[64]={}, modes[64]={}, pwm[64]={};
inline void (*handlers[64])()={};
inline std::vector<std::tuple<uint64_t,int,int>> transitions;
inline uint32_t micros() { return uint32_t(mockUs); }
inline uint32_t millis() { return uint32_t(mockUs/1000); }
inline void pinMode(int pin,int mode) { modes[pin]=mode; }
inline int digitalRead(int pin) { return gpio[pin]; }
inline void digitalWrite(int pin,int level) {
  gpio[pin]=level; transitions.emplace_back(mockUs,pin,level);
}
inline void analogWrite(int pin,int value) { pwm[pin]=value; }
inline void analogWriteResolution(int,int) {}
inline void analogWriteFrequency(int,int) {}
inline int digitalPinToInterrupt(int pin) { return pin; }
inline void attachInterrupt(int pin,void (*fn)(),int) { handlers[pin]=fn; }
inline void noInterrupts() {}
inline void interrupts() {}
template<class T> T constrain(T x,T lo,T hi) { return x<lo ? lo : x>hi ? hi : x; }
struct FakeSerial {
  std::string output;
  int room=2048;
  void begin(int,int=0,int=0,int=0) {}
  void setTxBufferSize(int) {}
  int available() { return 0; }
  int read() { return -1; }
  int availableForWrite() { return room; }
  void print(char c) { output+=c; }
  void print(const char* s) { output+=s; }
  size_t write(const uint8_t* s,size_t n) { output.append((const char*)s,n); return n; }
};
inline FakeSerial Serial,Serial2;
