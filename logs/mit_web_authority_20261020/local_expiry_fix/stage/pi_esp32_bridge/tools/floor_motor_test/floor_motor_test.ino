#include <Arduino.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

// Temporary, open-loop floor-test firmware. This sketch never modifies the
// production esp32_robot motor-enable policy. A test can start only from a
// checksummed R1 CMD frame, is latched after one run, and must be re-armed by
// an explicit zero command.

namespace {

constexpr int LEFT_PWM_PIN = 14;
constexpr int LEFT_IN1_PIN = 18;
constexpr int LEFT_IN2_PIN = 19;
constexpr int RIGHT_PWM_PIN = 25;
constexpr int RIGHT_IN1_PIN = 26;
constexpr int RIGHT_IN2_PIN = 27;
constexpr int LEFT_ENCODER_A_PIN = 34;
constexpr int LEFT_ENCODER_B_PIN = 35;
constexpr int RIGHT_ENCODER_A_PIN = 32;
constexpr int RIGHT_ENCODER_B_PIN = 33;

constexpr float LEFT_CPR = 747.8f;
constexpr float RIGHT_CPR = 749.2f;
constexpr float WHEEL_RADIUS_M = 0.034f;
constexpr float WHEEL_CIRCUMFERENCE_M = 2.0f * PI * WHEEL_RADIUS_M;

constexpr uint32_t COMMAND_WATCHDOG_MS = 250;
constexpr uint32_t INITIAL_EDGE_TIMEOUT_MS = 300;
constexpr uint32_t EDGE_STALL_TIMEOUT_MS = 250;
constexpr uint32_t SETTLE_TIME_MS = 500;
constexpr uint32_t TELEMETRY_PERIOD_MS = 50;
constexpr uint32_t DIAGNOSTIC_SAMPLE_PERIOD_MS = 100;
constexpr uint32_t IDLE_DIAGNOSTIC_SAMPLE_PERIOD_MS = 500;
constexpr uint32_t CONTROL_PERIOD_MS = 5;
constexpr uint32_t ENCODER_500_TIMEOUT_MS = 500;
constexpr uint32_t ENCODER_1000_TIMEOUT_MS = 1000;
constexpr uint32_t ENCODER_1500_TIMEOUT_MS = 1500;
constexpr uint32_t STRESS_TIMEOUT_MS = 3000;
constexpr uint32_t PULSE_TIMEOUT_MS = 800;
constexpr uint32_t STRAIGHT_TIMEOUT_MS = 1000;
constexpr uint32_t DISTANCE_TIMEOUT_MS = 5000;
constexpr uint32_t ONE_METER_TIMEOUT_MS = 13000;
constexpr float PULSE_DISTANCE_LIMIT_M = 0.30f;
constexpr float DISTANCE_TARGET_M = 0.50f;
constexpr float ONE_METER_TARGET_M = 1.00f;
constexpr int32_t WRONG_DIRECTION_COUNTS = 4;
constexpr size_t RX_CAPACITY = 192;
constexpr uint8_t EVENT_CAPACITY = 8;

volatile int32_t encoderLeft = 0;
volatile int32_t encoderRight = 0;
volatile uint32_t leftAEdges = 0;
volatile uint32_t leftBEdges = 0;
volatile uint32_t rightAEdges = 0;
volatile uint32_t rightBEdges = 0;
volatile uint32_t leftDiscontinuities = 0;
volatile uint32_t rightDiscontinuities = 0;
volatile uint8_t previousLeftAB = 0;
volatile uint8_t previousRightAB = 0;
portMUX_TYPE encoderMux = portMUX_INITIALIZER_UNLOCKED;

struct TransitionEvent {
  uint32_t timestampMs;
  uint32_t testElapsedMs;
  int32_t count;
  uint32_t aEdges;
  uint32_t bEdges;
  uint32_t discontinuities;
  uint32_t sinceAEdgeMs;
  uint32_t sinceBEdgeMs;
  uint8_t previousAB;
  uint8_t currentAB;
  uint8_t left;
  uint8_t aEdge;
  uint16_t run;
};

volatile TransitionEvent transitionEvents[EVENT_CAPACITY];
volatile uint8_t eventWriteIndex = 0;
volatile uint8_t eventReadIndex = 0;
volatile uint32_t droppedEvents = 0;
volatile uint32_t isrLastLeftAEdgeMs = 0;
volatile uint32_t isrLastLeftBEdgeMs = 0;
volatile uint32_t isrLastRightAEdgeMs = 0;
volatile uint32_t isrLastRightBEdgeMs = 0;

struct EncoderSnapshot {
  int32_t left;
  int32_t right;
  uint32_t leftA;
  uint32_t leftB;
  uint32_t rightA;
  uint32_t rightB;
  uint32_t leftDiscontinuity;
  uint32_t rightDiscontinuity;
};

enum class TestState { IDLE, ACTIVE, SETTLING, FINISHED };
enum class TestMode {
  ENCODER_500,
  ENCODER_1000,
  ENCODER_1500,
  RIGHT_ONLY_3000,
  LEFT_ONLY_3000,
  BOTH_3000,
  PULSE,
  DISTANCE,
  ONE_METER
};

TestState testState = TestState::IDLE;
TestMode testMode = TestMode::ENCODER_500;
EncoderSnapshot startSnapshot{};
EncoderSnapshot previousRpmSnapshot{};
EncoderSnapshot lastEdgeSnapshot{};
uint32_t testStartMs = 0;
uint32_t motorStopMs = 0;
uint32_t motorDurationMs = 0;
uint32_t lastCommandMs = 0;
uint32_t lastControlMs = 0;
uint32_t lastTelemetryMs = 0;
uint32_t lastDiagnosticSampleMs = 0;
uint32_t previousRpmMs = 0;
uint32_t lastLeftAEdgeMs = 0;
uint32_t lastLeftBEdgeMs = 0;
uint32_t lastRightAEdgeMs = 0;
uint32_t lastRightBEdgeMs = 0;
uint16_t telemetrySequence = 0;
uint16_t resultSequence = 0;
uint16_t diagnosticSequence = 0;
uint16_t runSequence = 0;
int selectedPwm = 0;
float measuredLeftRpm = 0.0f;
float measuredRightRpm = 0.0f;
const char* stopReason = "NONE";
char rxLine[RX_CAPACITY];
size_t rxLength = 0;
bool rxOverflow = false;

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
  snprintf(payload, sizeof(payload), "R1,ACK,%u,%s", sequence, status);
  sendPayload(payload);
}

void sendError(uint16_t sequence, const char* code) {
  char payload[96];
  snprintf(payload, sizeof(payload), "R1,ERR,%u,%s", sequence, code);
  sendPayload(payload);
}

void IRAM_ATTR updateTransition(bool left, bool aEdge) {
  const int aPin = left ? LEFT_ENCODER_A_PIN : RIGHT_ENCODER_A_PIN;
  const int bPin = left ? LEFT_ENCODER_B_PIN : RIGHT_ENCODER_B_PIN;
  const uint32_t nowMs = millis();
  const uint8_t currentAB =
      (static_cast<uint8_t>(digitalRead(aPin)) << 1) |
      static_cast<uint8_t>(digitalRead(bPin));

  portENTER_CRITICAL_ISR(&encoderMux);
  volatile uint8_t& previousAB = left ? previousLeftAB : previousRightAB;
  volatile uint32_t& discontinuities =
      left ? leftDiscontinuities : rightDiscontinuities;
  volatile uint32_t& lastAEdgeMs =
      left ? isrLastLeftAEdgeMs : isrLastRightAEdgeMs;
  volatile uint32_t& lastBEdgeMs =
      left ? isrLastLeftBEdgeMs : isrLastRightBEdgeMs;
  const uint8_t oldAB = previousAB;
  const bool discontinuity = (oldAB ^ currentAB) == 0x03;
  const uint32_t sinceAEdgeMs = nowMs - lastAEdgeMs;
  const uint32_t sinceBEdgeMs = nowMs - lastBEdgeMs;
  previousAB = currentAB;

  if (left) {
    if (aEdge) {
      ++leftAEdges;
      encoderLeft += ((currentAB >> 1) == (currentAB & 1)) ? 1 : -1;
      lastAEdgeMs = nowMs;
    } else {
      ++leftBEdges;
      lastBEdgeMs = nowMs;
    }
  } else {
    if (aEdge) {
      ++rightAEdges;
      encoderRight += ((currentAB >> 1) == (currentAB & 1)) ? 1 : -1;
      lastAEdgeMs = nowMs;
    } else {
      ++rightBEdges;
      lastBEdgeMs = nowMs;
    }
  }

  if (discontinuity) {
    ++discontinuities;
    const uint8_t next = (eventWriteIndex + 1U) % EVENT_CAPACITY;
    if (next == eventReadIndex) {
      ++droppedEvents;
    } else {
      volatile TransitionEvent& event = transitionEvents[eventWriteIndex];
      event.timestampMs = nowMs;
      event.testElapsedMs = nowMs - testStartMs;
      event.count = left ? encoderLeft : encoderRight;
      event.aEdges = left ? leftAEdges : rightAEdges;
      event.bEdges = left ? leftBEdges : rightBEdges;
      event.discontinuities = discontinuities;
      event.sinceAEdgeMs = sinceAEdgeMs;
      event.sinceBEdgeMs = sinceBEdgeMs;
      event.previousAB = oldAB;
      event.currentAB = currentAB;
      event.left = left ? 1U : 0U;
      event.aEdge = aEdge ? 1U : 0U;
      event.run = runSequence;
      eventWriteIndex = next;
    }
  }
  portEXIT_CRITICAL_ISR(&encoderMux);
}

void IRAM_ATTR leftAIsr() { updateTransition(true, true); }
void IRAM_ATTR leftBIsr() { updateTransition(true, false); }
void IRAM_ATTR rightAIsr() { updateTransition(false, true); }
void IRAM_ATTR rightBIsr() { updateTransition(false, false); }

EncoderSnapshot snapshot() {
  EncoderSnapshot result;
  portENTER_CRITICAL(&encoderMux);
  result.left = encoderLeft;
  result.right = encoderRight;
  result.leftA = leftAEdges;
  result.leftB = leftBEdges;
  result.rightA = rightAEdges;
  result.rightB = rightBEdges;
  result.leftDiscontinuity = leftDiscontinuities;
  result.rightDiscontinuity = rightDiscontinuities;
  portEXIT_CRITICAL(&encoderMux);
  return result;
}

bool takeTransitionEvent(TransitionEvent& result) {
  portENTER_CRITICAL(&encoderMux);
  if (eventReadIndex == eventWriteIndex) {
    portEXIT_CRITICAL(&encoderMux);
    return false;
  }
  volatile TransitionEvent& source = transitionEvents[eventReadIndex];
  result.timestampMs = source.timestampMs;
  result.testElapsedMs = source.testElapsedMs;
  result.count = source.count;
  result.aEdges = source.aEdges;
  result.bEdges = source.bEdges;
  result.discontinuities = source.discontinuities;
  result.sinceAEdgeMs = source.sinceAEdgeMs;
  result.sinceBEdgeMs = source.sinceBEdgeMs;
  result.previousAB = source.previousAB;
  result.currentAB = source.currentAB;
  result.left = source.left;
  result.aEdge = source.aEdge;
  result.run = source.run;
  eventReadIndex = (eventReadIndex + 1U) % EVENT_CAPACITY;
  portEXIT_CRITICAL(&encoderMux);
  return true;
}

void sendPendingTransitionEvent() {
  TransitionEvent event{};
  if (!takeTransitionEvent(event)) return;
  char payload[240];
  snprintf(
      payload, sizeof(payload),
      "R1,HELLO,%u,encoder_event,%u,%lu,%lu,%s,%s,%u,%u,%ld,%lu,%lu,%lu,%lu,%lu",
      diagnosticSequence++, event.run,
      static_cast<unsigned long>(event.timestampMs),
      static_cast<unsigned long>(event.testElapsedMs),
      event.left ? "LEFT" : "RIGHT", event.aEdge ? "A" : "B",
      static_cast<unsigned int>(event.previousAB),
      static_cast<unsigned int>(event.currentAB),
      static_cast<long>(event.count),
      static_cast<unsigned long>(event.aEdges),
      static_cast<unsigned long>(event.bEdges),
      static_cast<unsigned long>(event.discontinuities),
      static_cast<unsigned long>(event.sinceAEdgeMs),
      static_cast<unsigned long>(event.sinceBEdgeMs));
  sendPayload(payload);
}

void sendDiagnosticSample(uint32_t now) {
  const bool active = testState == TestState::ACTIVE;
  const uint32_t period =
      active ? DIAGNOSTIC_SAMPLE_PERIOD_MS : IDLE_DIAGNOSTIC_SAMPLE_PERIOD_MS;
  if (now - lastDiagnosticSampleMs < period) return;
  lastDiagnosticSampleMs = now;
  const EncoderSnapshot current = snapshot();
  char payload[240];
  snprintf(
      payload, sizeof(payload),
      "R1,HELLO,%u,encoder_sample,%u,%lu,%lu,%ld,%ld,%lu,%lu,%lu,%lu,%lu,%lu",
      diagnosticSequence++, runSequence, static_cast<unsigned long>(now),
      static_cast<unsigned long>(active ? now - testStartMs : 0U),
      static_cast<long>(current.left), static_cast<long>(current.right),
      static_cast<unsigned long>(current.leftA),
      static_cast<unsigned long>(current.leftB),
      static_cast<unsigned long>(current.rightA),
      static_cast<unsigned long>(current.rightB),
      static_cast<unsigned long>(current.leftDiscontinuity),
      static_cast<unsigned long>(current.rightDiscontinuity));
  sendPayload(payload);
}

void stopAllMotors() {
  analogWrite(LEFT_PWM_PIN, 0);
  analogWrite(RIGHT_PWM_PIN, 0);
  digitalWrite(LEFT_IN1_PIN, LOW);
  digitalWrite(LEFT_IN2_PIN, LOW);
  digitalWrite(RIGHT_IN1_PIN, LOW);
  digitalWrite(RIGHT_IN2_PIN, LOW);
}

bool drivesLeft(TestMode mode) {
  return mode != TestMode::RIGHT_ONLY_3000;
}

bool drivesRight(TestMode mode) {
  return mode != TestMode::LEFT_ONLY_3000;
}

bool isStressMode(TestMode mode) {
  return mode == TestMode::RIGHT_ONLY_3000 ||
         mode == TestMode::LEFT_ONLY_3000 || mode == TestMode::BOTH_3000;
}

void driveSelectedForward(TestMode mode, int pwm) {
  // Physically verified forward direction: left raw positive, right raw
  // negative. This encoder-load diagnostic is hard-locked to PWM110.
  pwm = 110;
  if (drivesLeft(mode)) {
    digitalWrite(LEFT_IN1_PIN, LOW);
    digitalWrite(LEFT_IN2_PIN, HIGH);
    analogWrite(LEFT_PWM_PIN, pwm);
  } else {
    analogWrite(LEFT_PWM_PIN, 0);
    digitalWrite(LEFT_IN1_PIN, LOW);
    digitalWrite(LEFT_IN2_PIN, LOW);
  }
  if (drivesRight(mode)) {
    digitalWrite(RIGHT_IN1_PIN, LOW);
    digitalWrite(RIGHT_IN2_PIN, HIGH);
    analogWrite(RIGHT_PWM_PIN, pwm);
  } else {
    analogWrite(RIGHT_PWM_PIN, 0);
    digitalWrite(RIGHT_IN1_PIN, LOW);
    digitalWrite(RIGHT_IN2_PIN, LOW);
  }
}

const char* modeText(TestMode mode) {
  switch (mode) {
    case TestMode::ENCODER_500: return "ENCODER_500";
    case TestMode::ENCODER_1000: return "ENCODER_1000";
    case TestMode::ENCODER_1500: return "ENCODER_1500";
    case TestMode::RIGHT_ONLY_3000: return "RIGHT_ONLY_3000";
    case TestMode::LEFT_ONLY_3000: return "LEFT_ONLY_3000";
    case TestMode::BOTH_3000: return "BOTH_3000";
    case TestMode::PULSE: return "PULSE";
    case TestMode::DISTANCE: return "DISTANCE";
    case TestMode::ONE_METER: return "ONE_METER";
  }
  return "UNKNOWN";
}

uint32_t hardTimeoutMs() {
  switch (testMode) {
    case TestMode::ENCODER_500: return ENCODER_500_TIMEOUT_MS;
    case TestMode::ENCODER_1000: return ENCODER_1000_TIMEOUT_MS;
    case TestMode::ENCODER_1500: return ENCODER_1500_TIMEOUT_MS;
    case TestMode::RIGHT_ONLY_3000:
    case TestMode::LEFT_ONLY_3000:
    case TestMode::BOTH_3000: return STRESS_TIMEOUT_MS;
    case TestMode::PULSE: return PULSE_TIMEOUT_MS;
    case TestMode::DISTANCE: return DISTANCE_TIMEOUT_MS;
    case TestMode::ONE_METER: return ONE_METER_TIMEOUT_MS;
  }
  return PULSE_TIMEOUT_MS;
}

float distanceLimitM() {
  if (isStressMode(testMode)) return INFINITY;
  if (testMode == TestMode::DISTANCE) return DISTANCE_TARGET_M;
  if (testMode == TestMode::ONE_METER) return ONE_METER_TARGET_M;
  return PULSE_DISTANCE_LIMIT_M;
}

float leftDistanceM(const EncoderSnapshot& current) {
  const int32_t normalized = current.left - startSnapshot.left;
  return static_cast<float>(normalized) / LEFT_CPR * WHEEL_CIRCUMFERENCE_M;
}

float rightDistanceM(const EncoderSnapshot& current) {
  const int32_t normalized = -(current.right - startSnapshot.right);
  return static_cast<float>(normalized) / RIGHT_CPR * WHEEL_CIRCUMFERENCE_M;
}

void beginSettling(const char* reason) {
  if (testState != TestState::ACTIVE) return;
  stopAllMotors();
  motorStopMs = millis();
  motorDurationMs = motorStopMs - testStartMs;
  stopReason = reason;
  testState = TestState::SETTLING;
}

void sendSettledResult() {
  const EncoderSnapshot current = snapshot();
  const int32_t deltaLeft = current.left - startSnapshot.left;
  const int32_t deltaRight = current.right - startSnapshot.right;
  char payload[240];
  // HELLO is intentionally used for the temporary diagnostic result so the
  // unmodified ROS bridge records it at INFO level while continuing to parse
  // standard R1 telemetry.
  snprintf(
      payload, sizeof(payload),
      "R1,HELLO,%u,floor_result,%s,%d,%s,%ld,%ld,%lu,%lu,%lu,%lu,%lu,%lu,%lu",
      resultSequence++, modeText(testMode), selectedPwm, stopReason,
      static_cast<long>(deltaLeft), static_cast<long>(deltaRight),
      static_cast<unsigned long>(current.leftA - startSnapshot.leftA),
      static_cast<unsigned long>(current.leftB - startSnapshot.leftB),
      static_cast<unsigned long>(current.rightA - startSnapshot.rightA),
      static_cast<unsigned long>(current.rightB - startSnapshot.rightB),
      static_cast<unsigned long>(current.leftDiscontinuity -
                                 startSnapshot.leftDiscontinuity),
      static_cast<unsigned long>(current.rightDiscontinuity -
                                 startSnapshot.rightDiscontinuity),
      static_cast<unsigned long>(motorDurationMs));
  sendPayload(payload);
}

void startTest(TestMode mode, int pwm) {
  if (testState != TestState::IDLE) return;
  stopAllMotors();
  testMode = mode;
  selectedPwm = pwm;
  ++runSequence;
  startSnapshot = snapshot();
  previousRpmSnapshot = startSnapshot;
  lastEdgeSnapshot = startSnapshot;
  testStartMs = millis();
  lastDiagnosticSampleMs = testStartMs - DIAGNOSTIC_SAMPLE_PERIOD_MS;
  portENTER_CRITICAL(&encoderMux);
  eventReadIndex = eventWriteIndex;
  droppedEvents = 0;
  isrLastLeftAEdgeMs = testStartMs;
  isrLastLeftBEdgeMs = testStartMs;
  isrLastRightAEdgeMs = testStartMs;
  isrLastRightBEdgeMs = testStartMs;
  portEXIT_CRITICAL(&encoderMux);
  previousRpmMs = testStartMs;
  lastLeftAEdgeMs = testStartMs;
  lastLeftBEdgeMs = testStartMs;
  lastRightAEdgeMs = testStartMs;
  lastRightBEdgeMs = testStartMs;
  measuredLeftRpm = 0.0f;
  measuredRightRpm = 0.0f;
  stopReason = "NONE";
  testState = TestState::ACTIVE;
  driveSelectedForward(mode, pwm);
}

bool channelFailed(uint32_t edges, uint32_t startEdges, uint32_t lastEdgeMs,
                   uint32_t now) {
  if (edges == startEdges)
    return now - testStartMs >= INITIAL_EDGE_TIMEOUT_MS;
  return now - lastEdgeMs >= EDGE_STALL_TIMEOUT_MS;
}

void updateTest(uint32_t now) {
  if (testState == TestState::SETTLING) {
    stopAllMotors();
    if (now - motorStopMs >= SETTLE_TIME_MS) {
      sendSettledResult();
      testState = TestState::FINISHED;
    }
    return;
  }
  if (testState != TestState::ACTIVE) {
    stopAllMotors();
    return;
  }

  const EncoderSnapshot current = snapshot();
  if (current.leftA != lastEdgeSnapshot.leftA) lastLeftAEdgeMs = now;
  if (current.leftB != lastEdgeSnapshot.leftB) lastLeftBEdgeMs = now;
  if (current.rightA != lastEdgeSnapshot.rightA) lastRightAEdgeMs = now;
  if (current.rightB != lastEdgeSnapshot.rightB) lastRightBEdgeMs = now;
  lastEdgeSnapshot = current;

  if (current.leftDiscontinuity != startSnapshot.leftDiscontinuity) {
    beginSettling("LEFT_DISCONTINUITY");
    return;
  }
  if (current.rightDiscontinuity != startSnapshot.rightDiscontinuity) {
    beginSettling("RIGHT_DISCONTINUITY");
    return;
  }

  const int32_t normalizedLeft = current.left - startSnapshot.left;
  const int32_t normalizedRight = -(current.right - startSnapshot.right);
  const bool activeLeft = drivesLeft(testMode);
  const bool activeRight = drivesRight(testMode);
  if (!activeLeft &&
      (current.left != startSnapshot.left ||
       current.leftA != startSnapshot.leftA ||
       current.leftB != startSnapshot.leftB)) {
    beginSettling("LEFT_UNEXPECTED_ACTIVITY");
    return;
  }
  if (!activeRight &&
      (current.right != startSnapshot.right ||
       current.rightA != startSnapshot.rightA ||
       current.rightB != startSnapshot.rightB)) {
    beginSettling("RIGHT_UNEXPECTED_ACTIVITY");
    return;
  }
  if (activeLeft && normalizedLeft < -WRONG_DIRECTION_COUNTS) {
    beginSettling("LEFT_WRONG_DIRECTION");
    return;
  }
  if (activeRight && normalizedRight < -WRONG_DIRECTION_COUNTS) {
    beginSettling("RIGHT_WRONG_DIRECTION");
    return;
  }

  if (activeLeft &&
      channelFailed(current.leftA, startSnapshot.leftA, lastLeftAEdgeMs, now)) {
    beginSettling("LEFT_A_STALL");
    return;
  }
  if (activeLeft &&
      channelFailed(current.leftB, startSnapshot.leftB, lastLeftBEdgeMs, now)) {
    beginSettling("LEFT_B_STALL");
    return;
  }
  if (activeRight &&
      channelFailed(current.rightA, startSnapshot.rightA, lastRightAEdgeMs, now)) {
    beginSettling("RIGHT_A_STALL");
    return;
  }
  if (activeRight &&
      channelFailed(current.rightB, startSnapshot.rightB, lastRightBEdgeMs, now)) {
    beginSettling("RIGHT_B_STALL");
    return;
  }

  if (now - lastCommandMs > COMMAND_WATCHDOG_MS) {
    beginSettling("SERIAL_WATCHDOG");
    return;
  }
  const float centerDistance =
      0.5f * (leftDistanceM(current) + rightDistanceM(current));
  if (centerDistance >= distanceLimitM()) {
    beginSettling("DISTANCE_REACHED");
    return;
  }
  if (now - testStartMs >= hardTimeoutMs()) {
    beginSettling("HARD_TIMEOUT");
  }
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

bool decodeMode(float angular, TestMode& mode) {
  if (fabsf(angular - 20.0f) < 0.01f) {
    mode = TestMode::RIGHT_ONLY_3000;
    return true;
  }
  if (fabsf(angular - 21.0f) < 0.01f) {
    mode = TestMode::LEFT_ONLY_3000;
    return true;
  }
  if (fabsf(angular - 22.0f) < 0.01f) {
    mode = TestMode::BOTH_3000;
    return true;
  }
  if (fabsf(angular - 0.5f) < 0.01f) {
    mode = TestMode::ENCODER_500;
    return true;
  }
  if (fabsf(angular - 1.0f) < 0.01f) {
    mode = TestMode::ENCODER_1000;
    return true;
  }
  if (fabsf(angular - 1.5f) < 0.01f) {
    mode = TestMode::ENCODER_1500;
    return true;
  }
  if (fabsf(angular) < 0.01f) {
    mode = TestMode::PULSE;
    return true;
  }
  if (fabsf(angular - 5.0f) < 0.01f) {
    mode = TestMode::DISTANCE;
    return true;
  }
  if (fabsf(angular - 10.0f) < 0.01f) {
    mode = TestMode::ONE_METER;
    return true;
  }
  return false;
}

bool decodePwm(float linear, int& pwm) {
  pwm = static_cast<int>(lroundf(linear * 1000.0f));
  return pwm == 110 && fabsf(linear - 0.110f) < 0.002f;
}

void handleLine(char* line) {
  char* payload = nullptr;
  if (!verifyAndExtractPayload(line, payload)) {
    sendError(0, "BAD_FRAME");
    return;
  }

  char* save = nullptr;
  const char* version = strtok_r(payload, ",", &save);
  const char* type = strtok_r(nullptr, ",", &save);
  const char* sequenceText = strtok_r(nullptr, ",", &save);
  if (version == nullptr || strcmp(version, "R1") != 0 || type == nullptr ||
      sequenceText == nullptr) {
    sendError(0, "BAD_HEADER");
    return;
  }
  char* sequenceEnd = nullptr;
  const unsigned long parsedSequence = strtoul(sequenceText, &sequenceEnd, 10);
  if (*sequenceEnd != '\0' || parsedSequence > 65535UL) {
    sendError(0, "BAD_SEQUENCE");
    return;
  }
  const uint16_t sequence = static_cast<uint16_t>(parsedSequence);

  if (strcmp(type, "PING") == 0) {
    sendAck(sequence, "PONG");
    return;
  }
  if (strcmp(type, "CMD") != 0) {
    sendError(sequence, "UNKNOWN_TYPE");
    return;
  }

  const char* linearText = strtok_r(nullptr, ",", &save);
  const char* angularText = strtok_r(nullptr, ",", &save);
  char* linearEnd = nullptr;
  char* angularEnd = nullptr;
  const float linear = linearText == nullptr ? NAN : strtof(linearText, &linearEnd);
  const float angular = angularText == nullptr ? NAN : strtof(angularText, &angularEnd);
  if (linearText == nullptr || angularText == nullptr || *linearEnd != '\0' ||
      *angularEnd != '\0' || !isfinite(linear) || !isfinite(angular) ||
      strtok_r(nullptr, ",", &save) != nullptr) {
    sendError(sequence, "BAD_CMD");
    return;
  }

  lastCommandMs = millis();
  if (fabsf(linear) < 0.001f && fabsf(angular) < 0.001f) {
    if (testState == TestState::ACTIVE) beginSettling("STOP_COMMAND");
    if (testState == TestState::FINISHED) testState = TestState::IDLE;
    sendAck(sequence, testState == TestState::IDLE ? "ARMED" : "STOPPED");
    return;
  }

  int pwm = 0;
  TestMode mode = TestMode::ENCODER_500;
  if (!decodePwm(linear, pwm) || !decodeMode(angular, mode)) {
    sendError(sequence, "DIAGNOSTIC_RANGE");
    return;
  }
  if (testState == TestState::IDLE) startTest(mode, pwm);
  sendAck(sequence, testState == TestState::ACTIVE ? "RUNNING" : "LATCHED");
}

void pollSerial() {
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    if (c == '\n' || c == '\r') {
      if (!rxOverflow && rxLength > 0) {
        rxLine[rxLength] = '\0';
        handleLine(rxLine);
      }
      rxLength = 0;
      rxOverflow = false;
    } else if (!rxOverflow) {
      if (rxLength + 1 < RX_CAPACITY)
        rxLine[rxLength++] = c;
      else
        rxOverflow = true;
    }
  }
}

void updateRpm(uint32_t now) {
  if (now - previousRpmMs < TELEMETRY_PERIOD_MS) return;
  const EncoderSnapshot current = snapshot();
  const float dtMinutes = static_cast<float>(now - previousRpmMs) / 60000.0f;
  measuredLeftRpm =
      static_cast<float>(current.left - previousRpmSnapshot.left) /
      LEFT_CPR / dtMinutes;
  measuredRightRpm =
      static_cast<float>(current.right - previousRpmSnapshot.right) /
      RIGHT_CPR / dtMinutes;
  previousRpmSnapshot = current;
  previousRpmMs = now;
}

void sendTelemetry(uint32_t now) {
  if (now - lastTelemetryMs < TELEMETRY_PERIOD_MS) return;
  lastTelemetryMs = now;
  const EncoderSnapshot current = snapshot();
  const uint32_t commandAge =
      lastCommandMs == 0 ? 0xFFFFFFFFUL : now - lastCommandMs;
  char payload[180];
  snprintf(payload, sizeof(payload),
           "R1,TEL,%u,%lu,%ld,%ld,%.2f,%.2f,-1.0,-1.0,-1.0,%u,%lu",
           telemetrySequence++, static_cast<unsigned long>(now),
           static_cast<long>(current.left), static_cast<long>(current.right),
           measuredLeftRpm, measuredRightRpm,
           testState == TestState::ACTIVE ? 0U : 1U,
           static_cast<unsigned long>(commandAge));
  sendPayload(payload);
}

}  // namespace

void setup() {
  pinMode(LEFT_PWM_PIN, OUTPUT);
  pinMode(LEFT_IN1_PIN, OUTPUT);
  pinMode(LEFT_IN2_PIN, OUTPUT);
  pinMode(RIGHT_PWM_PIN, OUTPUT);
  pinMode(RIGHT_IN1_PIN, OUTPUT);
  pinMode(RIGHT_IN2_PIN, OUTPUT);
  stopAllMotors();

  pinMode(LEFT_ENCODER_A_PIN, INPUT);
  pinMode(LEFT_ENCODER_B_PIN, INPUT);
  pinMode(RIGHT_ENCODER_A_PIN, INPUT);
  pinMode(RIGHT_ENCODER_B_PIN, INPUT);
  previousLeftAB =
      (static_cast<uint8_t>(digitalRead(LEFT_ENCODER_A_PIN)) << 1) |
      static_cast<uint8_t>(digitalRead(LEFT_ENCODER_B_PIN));
  previousRightAB =
      (static_cast<uint8_t>(digitalRead(RIGHT_ENCODER_A_PIN)) << 1) |
      static_cast<uint8_t>(digitalRead(RIGHT_ENCODER_B_PIN));
  attachInterrupt(digitalPinToInterrupt(LEFT_ENCODER_A_PIN), leftAIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(LEFT_ENCODER_B_PIN), leftBIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(RIGHT_ENCODER_A_PIN), rightAIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(RIGHT_ENCODER_B_PIN), rightBIsr, CHANGE);

  Serial.begin(115200);
  delay(250);
  const uint32_t now = millis();
  isrLastLeftAEdgeMs = now;
  isrLastLeftBEdgeMs = now;
  isrLastRightAEdgeMs = now;
  isrLastRightBEdgeMs = now;
  lastControlMs = now;
  lastTelemetryMs = now;
  previousRpmMs = now;
  previousRpmSnapshot = snapshot();
  sendPayload("R1,HELLO,0,right_encoder_load_test,1,PWM110_ONLY,MOTORS_STOPPED");
}

void loop() {
  pollSerial();
  const uint32_t now = millis();
  if (now - lastControlMs >= CONTROL_PERIOD_MS) {
    lastControlMs = now;
    updateTest(now);
  }
  sendPendingTransitionEvent();
  sendDiagnosticSample(now);
  updateRpm(now);
  sendTelemetry(now);
}
