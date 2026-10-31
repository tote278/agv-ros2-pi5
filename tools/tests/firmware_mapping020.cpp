// Fake GPIO/serial only. Exercises real candidate motor path; no encoder/sensor tests.
#include <cassert>
#include <iostream>
#include "../../firmware_candidates/totet_mapping020/esp32_robot/esp32_robot.ino"
int tests=0;
#define PASS() (++tests)
void packet(float v,float w) {
 char payload[120],wire[140];snprintf(payload,sizeof(payload),"R1,CMD,1,%.5f,%.5f,120",v,w);
 snprintf(wire,sizeof(wire),"$%s*%02X",payload,checksum(payload));handlePacket(wire);
}
void cycle(float v,float w,int count=100) {
 for(int i=0;i<count;++i){packet(v,w);mockUs+=20000;updateMotorControl(millis());}
}
int main(){
 MappingWheels a{};assert(mappingWheels(.2f,0.f,a));assert(fabsf(a.left-.2f)<1e-6f&&a.left==a.right);PASS();
 assert(mappingWheels(.1f,.05f,a));assert(fabsf(a.right-a.left-.05f*.218f)<1e-6f);PASS();
 assert(!mappingWheels(.2001f,0.f,a)&&!mappingWheels(-.0801f,0.f,a)&&!mappingWheels(NAN,0.f,a));PASS();
 for(int duty: {110,120,140}) { mappingPwm=duty; for(int vi=-8;vi<=20;++vi)for(int wi=-30;wi<=30;++wi){
  assert(mappingWheels(vi/100.f,wi/100.f,a));
  int l=mappingPwmForWheel(a.left/.2f),r=mappingPwmForWheel(a.right/.2f);
  assert(abs(l)<=duty&&abs(r)<=duty);assert(l==0||abs(l)>=110);assert(r==0||abs(r)>=110);
 }}mappingPwm=120;PASS();
 cycle(.1f,0.f);int mid=appliedLeftPwm;cycle(.2f,0.f);assert(mid<appliedLeftPwm&&appliedLeftPwm==120);PASS();
 stopMotors();assert(appliedLeftPwm==0&&appliedRightPwm==0&&pwm[14]==0&&pwm[25]==0);PASS();
 cycle(.2f,0.f);packet(-.03f,0.f);mockUs+=20000;updateMotorControl(millis());assert(appliedLeftPwm==0&&appliedRightPwm==0);
 for(int i=0;i<4;++i){mockUs+=20000;lastCommandMs=millis();updateMotorControl(millis());assert(appliedLeftPwm==0);}
 mockUs+=20000;lastCommandMs=millis();updateMotorControl(millis());assert(appliedLeftPwm<0);PASS();
 cycle(.2f,0.f);mockUs+=520000;updateMotorControl(millis());assert(safetyStop&&appliedLeftPwm==0&&appliedRightPwm==0);PASS();
 cycle(.1f,0.f);int previous=appliedLeftPwm;packet(.2f,0.f);mockUs+=20000;updateMotorControl(millis());assert(appliedLeftPwm<=previous+1);PASS();
 cycle(.2f,0.f);packet(.201f,0.f);assert(appliedLeftPwm==0&&appliedRightPwm==0&&safetyStop);PASS();
 cycle(.2f,0.f);packet(0.f,0.f);mockUs+=20000;updateMotorControl(millis());assert(appliedLeftPwm==0&&appliedRightPwm==0);PASS();
 cycle(.2f,0.f);cycle(-.08f,0.f);assert(appliedLeftPwm<=-110&&appliedLeftPwm>=-120);PASS();
 std::cout<<"NATIVE_MAPPING_CASES="<<tests<<'\n';
}
