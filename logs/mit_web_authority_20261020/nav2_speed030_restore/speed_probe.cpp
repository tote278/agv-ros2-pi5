#include <cstdint>
#include <initializer_list>
#include <cstdlib>
#include <cstdio>
#include <cassert>
#include "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/robot_config.h"
#include "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/mapping_drive.h"
int main(){for(float v:{0.f,.10f,.20f,.25f,.30f}){MappingWheels wheels;bool ok=mappingWheels(v,0,wheels);assert(ok==(v<=.20f));printf("command=%.2f accepted=%s\n",v,ok?"true":"false");} MappingDuty duty;duty.apply(120,100);duty.stop(101);assert(duty.duty==0);puts("CPU-only command bounds and duty STOP PASS; no UART/motor access");}
