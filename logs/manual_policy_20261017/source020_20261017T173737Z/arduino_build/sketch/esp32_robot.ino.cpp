#line 1 "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/esp32_robot.ino"
#include <Arduino.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "robot_config.h"
#include "mapping_drive.h"
#include "ultrasonic_driver.h"
#if ROBOT_ENABLE_BNO055
#include "bno055_uart.h"
Bno055Uart bno055;
#endif

namespace {

constexpr char PROTOCOL_VERSION[] = "R1";
constexpr size_t RX_LINE_CAPACITY = 192;

volatile int32_t encoderLeft = 0;
volatile int32_t encoderRight = 0;
char rxLine[RX_LINE_CAPACITY];
size_t rxLength = 0;
bool rxOverflow = false;
uint16_t telemetrySequence = 0;
unsigned long lastCommandMs = 0;
unsigned long lastControlMs = 0;
unsigned long lastTelemetryMs = 0;
bool commandSeen = false;
bool safetyStop = true;
float targetLinear = 0.0f;
float targetAngular = 0.0f;
int mappingPwm = PWM_DEFAULT;
int appliedLeftPwm = 0;
int appliedRightPwm = 0;
MappingDuty leftDuty, rightDuty;
float measuredLeftRpm = 0.0f;
float measuredRightRpm = 0.0f;
float leftIntegral = 0.0f;
float rightIntegral = 0.0f;
float previousLeftError = 0.0f;
float previousRightError = 0.0f;
int32_t previousLeftCount = 0;
int32_t previousRightCount = 0;

struct UltrasonicSensor {
  int trigPin;
  int echoPin;
  float distanceMm;
};

UltrasonicSensor ultrasonic[] = {
    {ULTRASONIC_LEFT_TRIG_PIN, ULTRASONIC_LEFT_ECHO_PIN, -1.0f},
    {ULTRASONIC_CENTER_TRIG_PIN, ULTRASONIC_CENTER_ECHO_PIN, -1.0f},
    {ULTRASONIC_RIGHT_TRIG_PIN, ULTRASONIC_RIGHT_ECHO_PIN, -1.0f},
};

const int sonarTrigPins[] = {ULTRASONIC_LEFT_TRIG_PIN,
    ULTRASONIC_CENTER_TRIG_PIN, ULTRASONIC_RIGHT_TRIG_PIN};
const int sonarEchoPins[] = {ULTRASONIC_LEFT_ECHO_PIN,
    ULTRASONIC_CENTER_ECHO_PIN, ULTRASONIC_RIGHT_ECHO_PIN};
UltrasonicDriver sonar(sonarTrigPins, sonarEchoPins, ULTRASONIC_PERIOD_MS,
                      ULTRASONIC_TIMEOUT_US, ULTRASONIC_MAX_AGE_MS);
uint16_t sonarTelemetrySequence = 0;
void IRAM_ATTR leftSonarIsr() {
  sonar.edge(0, digitalRead(ULTRASONIC_LEFT_ECHO_PIN)==HIGH, micros());
}
void IRAM_ATTR centerSonarIsr() {
  sonar.edge(1, digitalRead(ULTRASONIC_CENTER_ECHO_PIN)==HIGH, micros());
}
void IRAM_ATTR rightSonarIsr() {
  sonar.edge(2, digitalRead(ULTRASONIC_RIGHT_ECHO_PIN)==HIGH, micros());
}

uint8_t checksum(const char* payload) {
  uint8_t value = 0;
  while (*payload != '\0') value ^= static_cast<uint8_t>(*payload++);
  return value;
}

void sendPayload(const char* payload) {
  char suffix[8];
  snprintf(suffix, sizeof(suffix), "*%02X\n", checksum(payload));
  Serial.print('$');
  Serial.print(payload);
  Serial.print(suffix);
}

void sendAck(uint16_t sequence, const char* status) {
  char payload[96];
  snprintf(payload, sizeof(payload), "%s,ACK,%u,%s", PROTOCOL_VERSION,
           sequence, status);
  sendPayload(payload);
}

void sendError(uint16_t sequence, const char* code) {
  char payload[96];
  snprintf(payload, sizeof(payload), "%s,ERR,%u,%s", PROTOCOL_VERSION,
           sequence, code);
  sendPayload(payload);
}

bool parseUnsigned16(const char* text, uint16_t& value) {
  if (text == nullptr || *text == '\0') return false;
  char* end = nullptr;
  const unsigned long parsed = strtoul(text, &end, 10);
  if (*end != '\0' || parsed > 65535UL) return false;
  value = static_cast<uint16_t>(parsed);
  return true;
}

bool parseFiniteFloat(const char* text, float& value) {
  if (text == nullptr || *text == '\0') return false;
  char* end = nullptr;
  value = strtof(text, &end);
  return *end == '\0' && isfinite(value);
}

bool verifyAndExtractPayload(char* line, char*& payload) {
  if (line[0] != '$') return false;
  char* star = strrchr(line, '*');
  if (star == nullptr || strlen(star + 1) != 2) return false;
  char* end = nullptr;
  const unsigned long received = strtoul(star + 1, &end, 16);
  if (*end != '\0' || received > 0xFFUL) return false;
  *star = '\0';
  payload = line + 1;
  return checksum(payload) == static_cast<uint8_t>(received);
}

void setMotor(int pwmPin, int in1Pin, int in2Pin, int sign, int signedPwm) {
#if ROBOT_ENABLE_MOTORS
  signedPwm = constrain(signedPwm * sign, -PWM_MAX_MAPPING, PWM_MAX_MAPPING);
  if (signedPwm == 0) {
    analogWrite(pwmPin, 0);
    digitalWrite(in1Pin, LOW);
    digitalWrite(in2Pin, LOW);
    return;
  }
  digitalWrite(in1Pin, signedPwm > 0 ? HIGH : LOW);
  digitalWrite(in2Pin, signedPwm > 0 ? LOW : HIGH);
  analogWrite(pwmPin, abs(signedPwm));
#else
  (void)pwmPin;
  (void)in1Pin;
  (void)in2Pin;
  (void)sign;
  (void)signedPwm;
#endif
}

void stopMotors() {
  leftDuty.stop(millis()); rightDuty.stop(millis());
  targetLinear = 0.0f;
  targetAngular = 0.0f;
  appliedLeftPwm = 0;
  appliedRightPwm = 0;
  leftIntegral = 0.0f;
  rightIntegral = 0.0f;
  setMotor(LEFT_PWM_PIN, LEFT_IN1_PIN, LEFT_IN2_PIN, LEFT_MOTOR_SIGN, 0);
  setMotor(RIGHT_PWM_PIN, RIGHT_IN1_PIN, RIGHT_IN2_PIN, RIGHT_MOTOR_SIGN, 0);
}

int pidOutput(float targetRpm, float actualRpm, float dt, float& integral,
              float& previousError) {
  if (fabsf(targetRpm) < 0.01f) {
    integral = 0.0f;
    previousError = 0.0f;
    return 0;
  }
  const float error = targetRpm - actualRpm;
  integral = constrain(integral + error * dt, -MAX_WHEEL_RPM, MAX_WHEEL_RPM);
  const float derivative = dt > 0.0f ? (error - previousError) / dt : 0.0f;
  previousError = error;
  const float feedForward = targetRpm / MAX_WHEEL_RPM * mappingPwm;
  float output = feedForward + MOTOR_KP * error + MOTOR_KI * integral +
                 MOTOR_KD * derivative;
  output = constrain(output, -static_cast<float>(mappingPwm),
                     static_cast<float>(mappingPwm));
  if (fabsf(output) > 0.5f && fabsf(output) < PWM_MIN_ACTIVE) {
    output = copysignf(static_cast<float>(PWM_MIN_ACTIVE), output);
  }
  return static_cast<int>(lroundf(output));
}

int mappingPwmForWheel(float normalizedWheel) {
  const float normalized = constrain(fabsf(normalizedWheel), 0.0f, 1.0f);
  if (normalized < 0.00001f) return 0;
  const float scaled = PWM_MIN_ACTIVE +
                       normalized * (mappingPwm - PWM_MIN_ACTIVE);
  const int magnitude = constrain(static_cast<int>(lroundf(scaled)),
                                  PWM_MIN_ACTIVE, mappingPwm);
  return normalizedWheel > 0.0f ? magnitude : -magnitude;
}

void updateMotorControl(unsigned long nowMs) {
  const unsigned long elapsedMs = nowMs - lastControlMs;
  if (elapsedMs < CONTROL_PERIOD_MS) return;
  lastControlMs = nowMs;
  int32_t leftCount;
  int32_t rightCount;
  noInterrupts();
  leftCount = encoderLeft;
  rightCount = encoderRight;
  interrupts();
  const float dt = elapsedMs / 1000.0f;
  measuredLeftRpm = (leftCount - previousLeftCount) * 60.0f /
                    (LEFT_COUNTS_PER_REV * dt);
  measuredRightRpm = (rightCount - previousRightCount) * 60.0f /
                     (RIGHT_COUNTS_PER_REV * dt);
  previousLeftCount = leftCount;
  previousRightCount = rightCount;
  if (!commandSeen || nowMs - lastCommandMs > COMMAND_TIMEOUT_MS) {
    stopMotors();
    safetyStop = true;
    return;
  }
  safetyStop = false;
  MappingWheels wheels;
  if (!mappingWheels(targetLinear,targetAngular,wheels)) {
    stopMotors(); safetyStop=true; commandSeen=false; return;
  }
  // Geometric wheel COMMANDS -> bounded open-loop duty. No physical-speed claim.
  appliedLeftPwm = leftDuty.apply(mappingPwmForWheel(wheels.left / MAPPING_COMMAND_WHEEL_SCALE_MPS),nowMs);
  appliedRightPwm = rightDuty.apply(mappingPwmForWheel(wheels.right / MAPPING_COMMAND_WHEEL_SCALE_MPS),nowMs);
  setMotor(LEFT_PWM_PIN, LEFT_IN1_PIN, LEFT_IN2_PIN, LEFT_MOTOR_SIGN,
           appliedLeftPwm);
  setMotor(RIGHT_PWM_PIN, RIGHT_IN1_PIN, RIGHT_IN2_PIN, RIGHT_MOTOR_SIGN,
           appliedRightPwm);
}

void IRAM_ATTR leftEncoderIsr() {
#if ROBOT_ENABLE_ENCODERS
  encoderLeft += (digitalRead(LEFT_ENCODER_A_PIN) ==
                  digitalRead(LEFT_ENCODER_B_PIN) ? 1 : -1) * LEFT_ENCODER_SIGN;
#endif
}

void IRAM_ATTR rightEncoderIsr() {
#if ROBOT_ENABLE_ENCODERS
  encoderRight += (digitalRead(RIGHT_ENCODER_A_PIN) ==
                   digitalRead(RIGHT_ENCODER_B_PIN) ? 1 : -1) * RIGHT_ENCODER_SIGN;
#endif
}

void updateUltrasonic() {
#if ROBOT_ENABLE_ULTRASONIC
  sonar.poll();
#endif
}

void handlePacket(char* line) {
  char* payload = nullptr;
  if (!verifyAndExtractPayload(line, payload)) {
    sendError(0, "BAD_FRAME");
    return;
  }
  char* save = nullptr;
  const char* version = strtok_r(payload, ",", &save);
  const char* type = strtok_r(nullptr, ",", &save);
  const char* sequenceText = strtok_r(nullptr, ",", &save);
  uint16_t sequence = 0;
  if (version == nullptr || strcmp(version, PROTOCOL_VERSION) != 0 ||
      type == nullptr || !parseUnsigned16(sequenceText, sequence)) {
    sendError(0, "BAD_HEADER");
    return;
  }
  if (strcmp(type, "CMD") == 0) {
    const char* linearText = strtok_r(nullptr, ",", &save);
    const char* angularText = strtok_r(nullptr, ",", &save);
    const char* mappingPwmText = strtok_r(nullptr, ",", &save);
    float linear;
    float angular;
    uint16_t requestedMappingPwm;
    if (!parseFiniteFloat(linearText, linear) ||
        !parseFiniteFloat(angularText, angular) ||
        !parseUnsigned16(mappingPwmText, requestedMappingPwm) ||
        strtok_r(nullptr, ",", &save) != nullptr) {
      sendError(sequence, "BAD_CMD");
      return;
    }
    MappingWheels checked;
    if (fabsf(linear) > MAX_LINEAR_MPS || fabsf(angular) > MAX_ANGULAR_RADPS ||
        !mappingWheels(linear,angular,checked)) {
      stopMotors(); commandSeen=false; safetyStop=true;
      sendError(sequence, "RANGE");
      return;
    }
    if (requestedMappingPwm < PWM_MIN_ACTIVE ||
        requestedMappingPwm > PWM_MAX_MAPPING) {
      sendError(sequence, "PWM_RANGE");
      return;
    }
    mappingPwm = static_cast<int>(requestedMappingPwm);
    targetLinear = linear;
    targetAngular = angular;
    lastCommandMs = millis();
    commandSeen = true;
#if ROBOT_ENABLE_MOTORS
    sendAck(sequence, "OK");
#else
    sendAck(sequence, "OUTPUT_DISABLED");
#endif
    return;
  }
  if (strcmp(type, "PING") == 0 && strtok_r(nullptr, ",", &save) == nullptr) {
    sendAck(sequence, "PONG");
    return;
  }
  sendError(sequence, "UNKNOWN_TYPE");
}

void pollSerial() {
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    if (c == '\n') {
      if (!rxOverflow && rxLength > 0) {
        if (rxLine[rxLength - 1] == '\r') --rxLength;
        rxLine[rxLength] = '\0';
        handlePacket(rxLine);
      } else if (rxOverflow) {
        sendError(0, "TOO_LONG");
      }
      rxLength = 0;
      rxOverflow = false;
    } else if (!rxOverflow) {
      if (rxLength + 1 < RX_LINE_CAPACITY) rxLine[rxLength++] = c;
      else rxOverflow = true;
    }
  }
}

void sendTelemetry(unsigned long nowMs) {
  if (nowMs - lastTelemetryMs < TELEMETRY_PERIOD_MS) return;
  lastTelemetryMs = nowMs;
  int32_t leftCount;
  int32_t rightCount;
  noInterrupts();
  leftCount = encoderLeft;
  rightCount = encoderRight;
  interrupts();
  const unsigned long commandAge = commandSeen ? nowMs - lastCommandMs : 0xFFFFFFFFUL;
#if ROBOT_ENABLE_ULTRASONIC
  UltrasonicDriver::Reading readings[3];
  for (uint8_t i=0; i<3; ++i) {
    readings[i]=sonar.reading(i, nowMs);
    // Round toward danger: e.g. 49.99mm must not serialize as safe 50.0mm.
    if (readings[i].result==UltrasonicDriver::VALID)
      readings[i].mm=floorf(readings[i].mm*10.f)/10.f;
    ultrasonic[i].distanceMm=readings[i].mm;
  }
#endif
  char payload[224];
  snprintf(payload, sizeof(payload),
           "%s,TEL,%u,%lu,%ld,%ld,%.2f,%.2f,%.1f,%.1f,%.1f,%u,%lu,%d,%d,%d,%lu",
           PROTOCOL_VERSION, telemetrySequence++, nowMs,
           static_cast<long>(leftCount), static_cast<long>(rightCount),
           measuredLeftRpm, measuredRightRpm, ultrasonic[0].distanceMm,
           ultrasonic[1].distanceMm, ultrasonic[2].distanceMm,
           safetyStop ? 1U : 0U, commandAge, appliedLeftPwm,
           appliedRightPwm, mappingPwm,
           static_cast<unsigned long>(PWM_FREQUENCY_HZ));
  sendPayload(payload);
#if ROBOT_ENABLE_ULTRASONIC
  // Optional companion: actual per-channel status/age, legacy TEL unchanged.
  // Skip rather than block watchdog when USB TX has no room; receiver expires.
  const int n=snprintf(payload, sizeof(payload),
      "%s,UST,%u,%lu,%.1f,%u,%lu,%.1f,%u,%lu,%.1f,%u,%lu",
      PROTOCOL_VERSION, sonarTelemetrySequence++, nowMs,
      readings[0].mm, unsigned(readings[0].result), static_cast<unsigned long>(readings[0].ageMs),
      readings[1].mm, unsigned(readings[1].result), static_cast<unsigned long>(readings[1].ageMs),
      readings[2].mm, unsigned(readings[2].result), static_cast<unsigned long>(readings[2].ageMs));
  if (n>0 && n<int(sizeof(payload)) && Serial.availableForWrite()>=n+5)
    sendPayload(payload);
#endif
}

void configureHardware() {
#if ROBOT_ENABLE_MOTORS
  pinMode(LEFT_PWM_PIN, OUTPUT);
  pinMode(LEFT_IN1_PIN, OUTPUT);
  pinMode(LEFT_IN2_PIN, OUTPUT);
  pinMode(RIGHT_PWM_PIN, OUTPUT);
  pinMode(RIGHT_IN1_PIN, OUTPUT);
  pinMode(RIGHT_IN2_PIN, OUTPUT);
  analogWriteResolution(LEFT_PWM_PIN, PWM_RESOLUTION_BITS);
  analogWriteFrequency(LEFT_PWM_PIN, PWM_FREQUENCY_HZ);
  analogWriteResolution(RIGHT_PWM_PIN, PWM_RESOLUTION_BITS);
  analogWriteFrequency(RIGHT_PWM_PIN, PWM_FREQUENCY_HZ);
  stopMotors();
#endif
#if ROBOT_ENABLE_ENCODERS
  pinMode(LEFT_ENCODER_A_PIN, INPUT);
  pinMode(LEFT_ENCODER_B_PIN, INPUT);
  pinMode(RIGHT_ENCODER_A_PIN, INPUT);
  pinMode(RIGHT_ENCODER_B_PIN, INPUT);
  attachInterrupt(digitalPinToInterrupt(LEFT_ENCODER_A_PIN), leftEncoderIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(RIGHT_ENCODER_A_PIN), rightEncoderIsr, CHANGE);
#endif
#if ROBOT_ENABLE_ULTRASONIC
  sonar.begin();
  attachInterrupt(digitalPinToInterrupt(ULTRASONIC_LEFT_ECHO_PIN), leftSonarIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ULTRASONIC_CENTER_ECHO_PIN), centerSonarIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ULTRASONIC_RIGHT_ECHO_PIN), rightSonarIsr, CHANGE);
#endif
}

}  // namespace

#line 409 "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/esp32_robot.ino"
void setup();
#line 432 "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/esp32_robot.ino"
void loop();
#line 409 "/home/nhomtote/robot_ws/firmware_candidates/totet_mapping020/esp32_robot/esp32_robot.ino"
void setup() {
#if ROBOT_ENABLE_BNO055
  // Reserve room for a complete optional IMU packet; its writes never block.
  Serial.setTxBufferSize(1024);
#endif
  Serial.begin(115200);
  configureHardware();
#if ROBOT_ENABLE_BNO055
  bno055.begin(BNO055_RX_PIN, BNO055_TX_PIN);
#endif
  lastControlMs = millis();
  lastTelemetryMs = millis();
  char hello[128];
  snprintf(hello, sizeof(hello),
           "%s,HELLO,0,esp32_robot,2,%u%u%u,%lu,%u,%d,%d,%d",
           PROTOCOL_VERSION, ROBOT_ENABLE_MOTORS, ROBOT_ENABLE_ENCODERS,
           ROBOT_ENABLE_ULTRASONIC,
           static_cast<unsigned long>(PWM_FREQUENCY_HZ),
           PWM_RESOLUTION_BITS, PWM_MIN_ACTIVE, PWM_DEFAULT,
           PWM_MAX_MAPPING);
  sendPayload(hello);
}

void loop() {
  pollSerial();
  const unsigned long nowMs = millis();
  updateMotorControl(nowMs);
  updateUltrasonic();
  sendTelemetry(nowMs);
#if ROBOT_ENABLE_BNO055
  bno055.poll(nowMs);
  bno055.telemetry(nowMs);
#endif
}

