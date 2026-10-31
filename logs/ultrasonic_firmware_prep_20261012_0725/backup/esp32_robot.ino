#include <Arduino.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "robot_config.h"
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

enum class SonarState { IDLE, TRIGGER_HIGH, WAIT_RISE, WAIT_FALL };
SonarState sonarState = SonarState::IDLE;
uint8_t sonarIndex = 0;
unsigned long sonarStateUs = 0;
unsigned long sonarLastStartMs = 0;
unsigned long sonarRiseUs = 0;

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
  const float linearNormalized = constrain(
      targetLinear / MAPPING_MAX_LINEAR_MPS, -1.0f, 1.0f);
  const float angularNormalized = constrain(
      targetAngular / MAPPING_MAX_ANGULAR_RADPS, -1.0f, 1.0f);
  float leftNormalized = linearNormalized - angularNormalized;
  float rightNormalized = linearNormalized + angularNormalized;
  const float largestMagnitude =
      fmaxf(1.0f, fmaxf(fabsf(leftNormalized), fabsf(rightNormalized)));
  leftNormalized /= largestMagnitude;
  rightNormalized /= largestMagnitude;
  // Temporary mapping mode is intentionally open-loop. Each wheel retains its
  // differential-drive ratio, while every active output stays inside the
  // bench-proven 1 kHz range. Encoder RPM is still measured and reported.
  appliedLeftPwm = mappingPwmForWheel(leftNormalized);
  appliedRightPwm = mappingPwmForWheel(rightNormalized);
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

void advanceSonar() {
  sonarIndex = (sonarIndex + 1) % 3;
  sonarState = SonarState::IDLE;
  sonarLastStartMs = millis();
}

void updateUltrasonic() {
#if ROBOT_ENABLE_ULTRASONIC
  UltrasonicSensor& sensor = ultrasonic[sonarIndex];
  if (sensor.trigPin < 0 || sensor.echoPin < 0) {
    advanceSonar();
    return;
  }
  const unsigned long nowUs = micros();
  switch (sonarState) {
    case SonarState::IDLE:
      if (millis() - sonarLastStartMs >= ULTRASONIC_PERIOD_MS) {
        digitalWrite(sensor.trigPin, HIGH);
        sonarStateUs = nowUs;
        sonarState = SonarState::TRIGGER_HIGH;
      }
      break;
    case SonarState::TRIGGER_HIGH:
      if (nowUs - sonarStateUs >= 10) {
        digitalWrite(sensor.trigPin, LOW);
        sonarStateUs = nowUs;
        sonarState = SonarState::WAIT_RISE;
      }
      break;
    case SonarState::WAIT_RISE:
      if (digitalRead(sensor.echoPin) == HIGH) {
        sonarRiseUs = nowUs;
        sonarState = SonarState::WAIT_FALL;
      } else if (nowUs - sonarStateUs > ULTRASONIC_TIMEOUT_US) {
        sensor.distanceMm = -1.0f;
        advanceSonar();
      }
      break;
    case SonarState::WAIT_FALL:
      if (digitalRead(sensor.echoPin) == LOW) {
        sensor.distanceMm = (nowUs - sonarRiseUs) * 0.343f * 0.5f;
        advanceSonar();
      } else if (nowUs - sonarRiseUs > ULTRASONIC_TIMEOUT_US) {
        sensor.distanceMm = -1.0f;
        advanceSonar();
      }
      break;
  }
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
    if (fabsf(linear) > MAX_LINEAR_MPS || fabsf(angular) > MAX_ANGULAR_RADPS) {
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
  for (UltrasonicSensor& sensor : ultrasonic) {
    if (sensor.trigPin >= 0 && sensor.echoPin >= 0) {
      pinMode(sensor.trigPin, OUTPUT);
      digitalWrite(sensor.trigPin, LOW);
      pinMode(sensor.echoPin, INPUT);
    }
  }
#endif
}

}  // namespace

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
