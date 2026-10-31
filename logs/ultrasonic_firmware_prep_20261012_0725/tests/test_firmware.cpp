#include <cassert>
#include <iostream>
#include "../candidate/esp32_robot/esp32_robot.ino"

int tests=0;
#define PASS(name) do { ++tests; std::cerr << "PASS " << name << '\n'; } while(0)
const int t[3]={13,21,22}, e[3]={36,39,23};
void tick(UltrasonicDriver& d, uint64_t us) { mockUs=us; d.poll(); }
void start(UltrasonicDriver& d,uint64_t us) {
  tick(d,us); tick(d,us+10); assert(gpio[t[0]]==LOW);
}
int main() {
  assert(pidOutput(0,0,.02f,leftIntegral,previousLeftError)==0);
  assert(pidOutput(0,0,.02f,rightIntegral,previousRightError)==0);
  {
    mockUs=0; UltrasonicDriver d(t,e,60,25000,400); d.begin();
    for(int i=0;i<3;++i) assert(d.reading(i,0).result==UltrasonicDriver::UNAVAILABLE);
    tick(d,59999); assert(gpio[13]==LOW);
    tick(d,60000); assert(gpio[13]==HIGH && gpio[21]==LOW && gpio[22]==LOW);
    tick(d,60009); assert(gpio[13]==HIGH); tick(d,60010); assert(gpio[13]==LOW);
    d.edge(1,true,61000); d.edge(1,false,62000); tick(d,62000);
    assert(d.reading(0,62).result==UltrasonicDriver::UNAVAILABLE);
    d.edge(0,true,62100); d.edge(0,false,64100); tick(d,65000);
    auto r=d.reading(0,65); assert(r.result==UltrasonicDriver::VALID);
    assert(fabs(r.mm-343.f)<.001 && r.ageMs>=1);
    PASS("startup,10us trigger, stagger, wrong-channel IRQ ignored, mm conversion");
    tick(d,124999); assert(gpio[21]==LOW); tick(d,125000); tick(d,125010);
    d.edge(1,true,125100); d.edge(1,false,125300); tick(d,125400);
    r=d.reading(1,125); assert(r.result==UltrasonicDriver::VALID && r.mm<50);
    PASS("one critical 200us ECHO immediately below5cm; no averaging");
    tick(d,185400); tick(d,185410);
    d.edge(2,true,185500); d.edge(2,false,187500); tick(d,187500);
    assert(d.reading(2,187).result==UltrasonicDriver::VALID);
    PASS("all three independent channels valid");
    assert(d.reading(0,465).result==UltrasonicDriver::STALE);
    assert(d.reading(0,465).mm==-1.f);
    PASS("cached measurement expires, no false clear");
  }
  {
    mockUs=0; UltrasonicDriver d(t,e,60,25000,400); d.begin(); start(d,60000);
    tick(d,85009); assert(d.reading(0,85).result==UltrasonicDriver::UNAVAILABLE);
    tick(d,85010); assert(d.reading(0,85).result==UltrasonicDriver::TIMEOUT);
    assert(d.reading(0,85).mm==-1.f);
    tick(d,145010); tick(d,145020); d.edge(1,true,145030);
    tick(d,170020); assert(d.reading(1,170).result==UltrasonicDriver::TIMEOUT);
    PASS("no rise and no fall timeout bounded25ms, invalid sentinel");
  }
  {
    mockUs=0; UltrasonicDriver d(t,e,60,25000,400); d.begin(); gpio[36]=HIGH;
    tick(d,60000); assert(d.reading(0,60).result==UltrasonicDriver::INVALID);
    gpio[36]=LOW; tick(d,120000); tick(d,120010);
    d.edge(1,true,120020); d.edge(1,true,120030); d.edge(1,false,120200);
    tick(d,120300); assert(d.reading(1,120).result==UltrasonicDriver::INVALID);
    tick(d,180300); tick(d,180310); d.edge(2,true,180320); d.edge(2,false,180320);
    tick(d,180400); assert(d.reading(2,180).result==UltrasonicDriver::INVALID);
    PASS("stuck high, duplicate rising noise, zero pulse invalid");
  }
  {
    mockUs=0; UltrasonicDriver d(t,e,60,25000,400); d.begin(); start(d,60000);
    d.edge(0,true,60100); d.edge(0,false,60300); tick(d,500000);
    assert(d.reading(0,500).result==UltrasonicDriver::STALE);
    PASS("delayed main loop preserves IRQ measurement time");
  }
  {
    mockUs=uint64_t(UINT32_MAX)-30000;
    UltrasonicDriver d(t,e,60,25000,400); d.begin();
    const uint64_t s=mockUs+60000; start(d,s);
    d.edge(0,true,uint32_t(s+20)); d.edge(0,false,uint32_t(s+1020)); tick(d,s+1100);
    assert(fabs(d.reading(0,millis()).mm-171.5f)<.001);
    PASS("micros uint32 wrap");
  }
  {
    mockUs=(uint64_t(UINT32_MAX)-20)*1000;
    UltrasonicDriver d(t,e,60,25000,400); d.begin();
    const uint64_t s=mockUs+60000; start(d,s);
    d.edge(0,true,uint32_t(s+20)); d.edge(0,false,uint32_t(s+1020)); tick(d,s+1100);
    assert(d.reading(0,millis()).result==UltrasonicDriver::VALID);
    assert(d.reading(0,uint32_t(millis()+401)).result==UltrasonicDriver::STALE);
    PASS("millis uint32 wrap and age expiry");
  }
  mockUs=0; Serial.output.clear(); setup();
  assert(encoderLeft==0 && encoderRight==0 && appliedLeftPwm==0 && appliedRightPwm==0);
  assert(modes[34]==INPUT && modes[35]==INPUT && handlers[34]==leftEncoderIsr);
  assert(handlers[36]==leftSonarIsr && handlers[39]==centerSonarIsr && handlers[23]==rightSonarIsr);
  for(int i=0;i<8000;++i) {mockUs+=100; loop();}
  assert(encoderLeft==0 && encoderRight==0 && safetyStop);
  assert(pwm[14]==0 && pwm[25]==0);
  PASS("stationary counters unchanged without IRQ; no CMD watchdog always STOP");
  gpio[34]=HIGH; gpio[35]=LOW;
  for(int i=0;i<1478;++i) leftEncoderIsr();
  assert(encoderLeft==-1478 && encoderRight==0);
  PASS("1478 negative ISR events produce captured absolute count, not overflow");
  gpio[34]=gpio[35]=HIGH; leftEncoderIsr(); assert(encoderLeft==-1477);
  PASS("quadrature signs unchanged; counter delta one per ISR");
  // Simulated command only: never serial hardware. Existing watchdog unchanged.
  targetLinear=.1f; targetAngular=0; commandSeen=true; lastCommandMs=millis();
  mockUs+=20000; updateMotorControl(millis()); assert(appliedLeftPwm==120);
  mockUs+=501000; updateMotorControl(millis());
  assert(safetyStop && appliedLeftPwm==0 && appliedRightPwm==0);
  PASS("existing motor watchdog stops within control-period boundary");
  Serial.room=0; mockUs+=50000; sendTelemetry(millis());
  PASS("UST skips when TX unavailable; no sensor wait");
  Serial.room=2048;
  // Emit a real candidate serializer fixture with all three captured values.
  // Placement-new resets only the MOCK driver, never firmware running on ESP32.
  new (&sonar) UltrasonicDriver(sonarTrigPins,sonarEchoPins,60,25000,400);
  sonar.begin();
  for (uint8_t i=0;i<3;++i) {
    mockUs+=60000; sonar.poll(); mockUs+=10; sonar.poll();
    sonar.edge(i,true,micros()+10);
    const uint32_t width=i==0 ? 291 : 2000;
    sonar.edge(i,false,micros()+10+width);
    mockUs+=20+width; sonar.poll();
  }
  mockUs+=50000; sendTelemetry(millis());
  assert(ultrasonic[0].distanceMm<50.f && ultrasonic[1].distanceMm>300.f);
  PASS("actual TEL/UST serializer for three captured distances; no rounding out of danger");
  std::cout << Serial.output;
  std::cerr << "NATIVE_CASES=" << tests << '\n';
}
