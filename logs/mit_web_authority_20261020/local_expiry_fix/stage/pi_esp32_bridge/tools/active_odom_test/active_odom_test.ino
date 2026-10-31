#include <Arduino.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

// Temporary lifted-stand diagnostic firmware. The normal esp32_robot firmware
// and its ROBOT_ENABLE_MOTORS policy are intentionally not modified.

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

constexpr int TEST_PWM = 100;
constexpr float LEFT_CPR = 747.8f;
constexpr float RIGHT_CPR = 749.2f;
constexpr float TARGET_REVOLUTIONS = 3.0f;
constexpr float ROS_CUTOFF_REVOLUTIONS = 2.75f;
constexpr int32_t LEFT_TARGET_COUNTS = lroundf(LEFT_CPR * TARGET_REVOLUTIONS);
constexpr int32_t RIGHT_TARGET_COUNTS = lroundf(RIGHT_CPR * TARGET_REVOLUTIONS);
constexpr int32_t LEFT_ROS_CUTOFF_COUNTS =
    lroundf(LEFT_CPR * ROS_CUTOFF_REVOLUTIONS);
constexpr int32_t RIGHT_ROS_CUTOFF_COUNTS =
    lroundf(RIGHT_CPR * ROS_CUTOFF_REVOLUTIONS);
constexpr uint32_t SINGLE_TEST_TIMEOUT_MS = 5000;
constexpr uint32_t BOTH_TEST_TIMEOUT_MS = 2000;
constexpr uint32_t INITIAL_EDGE_TIMEOUT_MS = 700;
constexpr uint32_t EDGE_STALL_TIMEOUT_MS = 500;
constexpr uint32_t TELEMETRY_PERIOD_MS = 50;
constexpr size_t RX_CAPACITY = 192;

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

enum class TestMode { NONE, LEFT, RIGHT, BOTH };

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

TestMode testMode = TestMode::NONE;
bool testActive = false;
bool testFinished = false;
bool rosTriggeredTest = false;
uint32_t testStartMs = 0;
uint32_t lastTelemetryMs = 0;
uint16_t telemetrySequence = 0;
EncoderSnapshot startSnapshot{};
EncoderSnapshot lastEdgeSnapshot{};
uint32_t lastLeftAEdgeMs = 0;
uint32_t lastLeftBEdgeMs = 0;
uint32_t lastRightAEdgeMs = 0;
uint32_t lastRightBEdgeMs = 0;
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

void IRAM_ATTR updateTransition(bool left, bool aEdge) {
  const int aPin = left ? LEFT_ENCODER_A_PIN : RIGHT_ENCODER_A_PIN;
  const int bPin = left ? LEFT_ENCODER_B_PIN : RIGHT_ENCODER_B_PIN;
  const uint8_t currentAB =
      (static_cast<uint8_t>(digitalRead(aPin)) << 1) |
      static_cast<uint8_t>(digitalRead(bPin));

  portENTER_CRITICAL_ISR(&encoderMux);
  volatile uint8_t& previousAB = left ? previousLeftAB : previousRightAB;
  volatile uint32_t& discontinuities =
      left ? leftDiscontinuities : rightDiscontinuities;
  if ((previousAB ^ currentAB) == 0x03) ++discontinuities;
  previousAB = currentAB;

  if (left) {
    if (aEdge) {
      ++leftAEdges;
      encoderLeft += ((currentAB >> 1) == (currentAB & 1)) ? 1 : -1;
    } else {
      ++leftBEdges;
    }
  } else {
    if (aEdge) {
      ++rightAEdges;
      encoderRight += ((currentAB >> 1) == (currentAB & 1)) ? 1 : -1;
    } else {
      ++rightBEdges;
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

void stopAllMotors() {
  analogWrite(LEFT_PWM_PIN, 0);
  analogWrite(RIGHT_PWM_PIN, 0);
  digitalWrite(LEFT_IN1_PIN, LOW);
  digitalWrite(LEFT_IN2_PIN, LOW);
  digitalWrite(RIGHT_IN1_PIN, LOW);
  digitalWrite(RIGHT_IN2_PIN, LOW);
}

void driveForward(TestMode mode) {
  // This polarity is the physically calibrated robot-forward direction.
  if (mode == TestMode::LEFT || mode == TestMode::BOTH) {
    digitalWrite(LEFT_IN1_PIN, LOW);
    digitalWrite(LEFT_IN2_PIN, HIGH);
    analogWrite(LEFT_PWM_PIN, TEST_PWM);
  }
  if (mode == TestMode::RIGHT || mode == TestMode::BOTH) {
    digitalWrite(RIGHT_IN1_PIN, LOW);
    digitalWrite(RIGHT_IN2_PIN, HIGH);
    analogWrite(RIGHT_PWM_PIN, TEST_PWM);
  }
}

const char* modeText(TestMode mode) {
  switch (mode) {
    case TestMode::LEFT: return "LEFT";
    case TestMode::RIGHT: return "RIGHT";
    case TestMode::BOTH: return "BOTH";
    default: return "NONE";
  }
}

void finishTest(const char* reason) {
  stopAllMotors();
  const uint32_t now = millis();
  const EncoderSnapshot current = snapshot();
  const int32_t deltaLeft = current.left - startSnapshot.left;
  const int32_t deltaRight = current.right - startSnapshot.right;
  const uint32_t duration = now - testStartMs;
  const float leftRev = fabsf(static_cast<float>(deltaLeft)) / LEFT_CPR;
  const float rightRev = fabsf(static_cast<float>(deltaRight)) / RIGHT_CPR;
  const float leftRpm = duration > 0 ? leftRev * 60000.0f / duration : 0.0f;
  const float rightRpm = duration > 0 ? rightRev * 60000.0f / duration : 0.0f;

  testActive = false;
  testFinished = true;
  Serial.printf(
      "RESULT,mode=%s,PWM=%d,left_delta=%ld,right_delta=%ld,"
      "left_A_edges=%lu,left_B_edges=%lu,right_A_edges=%lu,right_B_edges=%lu,"
      "left_discontinuities=%lu,right_discontinuities=%lu,"
      "left_revolutions=%.4f,right_revolutions=%.4f,duration_ms=%lu,"
      "left_RPM=%.2f,right_RPM=%.2f,reason=%s,MOTORS_STOPPED=1\n",
      modeText(testMode), TEST_PWM, static_cast<long>(deltaLeft),
      static_cast<long>(deltaRight),
      static_cast<unsigned long>(current.leftA - startSnapshot.leftA),
      static_cast<unsigned long>(current.leftB - startSnapshot.leftB),
      static_cast<unsigned long>(current.rightA - startSnapshot.rightA),
      static_cast<unsigned long>(current.rightB - startSnapshot.rightB),
      static_cast<unsigned long>(current.leftDiscontinuity -
                                 startSnapshot.leftDiscontinuity),
      static_cast<unsigned long>(current.rightDiscontinuity -
                                 startSnapshot.rightDiscontinuity),
      leftRev, rightRev, static_cast<unsigned long>(duration), leftRpm,
      rightRpm, reason);
}

void startTest(TestMode mode, bool fromRos = false) {
  if (testActive || testFinished || mode == TestMode::NONE) return;
  stopAllMotors();
  testMode = mode;
  rosTriggeredTest = fromRos;
  startSnapshot = snapshot();
  lastEdgeSnapshot = startSnapshot;
  testStartMs = millis();
  lastLeftAEdgeMs = testStartMs;
  lastLeftBEdgeMs = testStartMs;
  lastRightAEdgeMs = testStartMs;
  lastRightBEdgeMs = testStartMs;
  testActive = true;
  const float cutoff = fromRos && mode != TestMode::BOTH
                           ? ROS_CUTOFF_REVOLUTIONS
                           : TARGET_REVOLUTIONS;
  Serial.printf("START,mode=%s,PWM=%d,cutoff_rev=%.2f,hard_timeout_ms=%lu\n",
                modeText(mode), TEST_PWM, cutoff,
                static_cast<unsigned long>(mode == TestMode::BOTH
                                               ? BOTH_TEST_TIMEOUT_MS
                                               : SINGLE_TEST_TIMEOUT_MS));
  driveForward(mode);
}

bool channelFailed(uint32_t edges, uint32_t startEdges, uint32_t lastEdgeMs,
                   uint32_t now) {
  if (edges == startEdges)
    return now - testStartMs >= INITIAL_EDGE_TIMEOUT_MS;
  return now - lastEdgeMs >= EDGE_STALL_TIMEOUT_MS;
}

void updateTest() {
  if (!testActive) return;
  const uint32_t now = millis();
  const EncoderSnapshot current = snapshot();

  if (current.leftA != lastEdgeSnapshot.leftA) lastLeftAEdgeMs = now;
  if (current.leftB != lastEdgeSnapshot.leftB) lastLeftBEdgeMs = now;
  if (current.rightA != lastEdgeSnapshot.rightA) lastRightAEdgeMs = now;
  if (current.rightB != lastEdgeSnapshot.rightB) lastRightBEdgeMs = now;
  lastEdgeSnapshot = current;

  const bool moveLeft = testMode == TestMode::LEFT || testMode == TestMode::BOTH;
  const bool moveRight = testMode == TestMode::RIGHT || testMode == TestMode::BOTH;
  if (moveLeft && current.leftDiscontinuity != startSnapshot.leftDiscontinuity) {
    finishTest("LEFT_ENCODER_DISCONTINUITY");
    return;
  }
  if (moveRight && current.rightDiscontinuity != startSnapshot.rightDiscontinuity) {
    finishTest("RIGHT_ENCODER_DISCONTINUITY");
    return;
  }
  if (moveLeft && channelFailed(current.leftA, startSnapshot.leftA,
                                lastLeftAEdgeMs, now)) {
    finishTest("LEFT_A_MISSING_OR_STALLED");
    return;
  }
  if (moveLeft && channelFailed(current.leftB, startSnapshot.leftB,
                                lastLeftBEdgeMs, now)) {
    finishTest("LEFT_B_MISSING_OR_STALLED");
    return;
  }
  if (moveRight && channelFailed(current.rightA, startSnapshot.rightA,
                                 lastRightAEdgeMs, now)) {
    finishTest("RIGHT_A_MISSING_OR_STALLED");
    return;
  }
  if (moveRight && channelFailed(current.rightB, startSnapshot.rightB,
                                 lastRightBEdgeMs, now)) {
    finishTest("RIGHT_B_MISSING_OR_STALLED");
    return;
  }

  const int32_t deltaLeft = current.left - startSnapshot.left;
  const int32_t deltaRight = current.right - startSnapshot.right;
  const int32_t leftTarget =
      rosTriggeredTest ? LEFT_ROS_CUTOFF_COUNTS : LEFT_TARGET_COUNTS;
  const int32_t rightTarget =
      rosTriggeredTest ? RIGHT_ROS_CUTOFF_COUNTS : RIGHT_TARGET_COUNTS;
  if (testMode == TestMode::LEFT && labs(deltaLeft) >= leftTarget) {
    finishTest("TARGET_REACHED");
    return;
  }
  if (testMode == TestMode::RIGHT && labs(deltaRight) >= rightTarget) {
    finishTest("TARGET_REACHED");
    return;
  }
  if (testMode == TestMode::BOTH && now - testStartMs >= BOTH_TEST_TIMEOUT_MS) {
    finishTest("TWO_SECOND_LIMIT");
    return;
  }
  if (testMode != TestMode::BOTH && now - testStartMs >= SINGLE_TEST_TIMEOUT_MS) {
    finishTest("FIVE_SECOND_TIMEOUT");
  }
}

void sendTelemetry() {
  const uint32_t now = millis();
  if (now - lastTelemetryMs < TELEMETRY_PERIOD_MS) return;
  lastTelemetryMs = now;
  const EncoderSnapshot current = snapshot();
  const uint32_t elapsed = testActive ? now - testStartMs : 0;
  const int32_t deltaLeft = current.left - startSnapshot.left;
  const int32_t deltaRight = current.right - startSnapshot.right;
  const float leftRpm = testActive && elapsed > 0
                            ? (static_cast<float>(deltaLeft) / LEFT_CPR) *
                                  60000.0f / elapsed
                            : 0.0f;
  const float rightRpm = testActive && elapsed > 0
                             ? (static_cast<float>(deltaRight) / RIGHT_CPR) *
                                   60000.0f / elapsed
                             : 0.0f;
  char payload[180];
  snprintf(payload, sizeof(payload),
           "R1,TEL,%u,%lu,%ld,%ld,%.2f,%.2f,-1.0,-1.0,-1.0,%u,0",
           telemetrySequence++, static_cast<unsigned long>(now),
           static_cast<long>(current.left), static_cast<long>(current.right),
           leftRpm, rightRpm, testActive ? 0U : 1U);
  sendPayload(payload);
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

void handleLine(char* line) {
  if (strcmp(line, "L") == 0 || strcmp(line, "l") == 0) {
    startTest(TestMode::LEFT);
    return;
  }
  if (strcmp(line, "R") == 0 || strcmp(line, "r") == 0) {
    startTest(TestMode::RIGHT);
    return;
  }
  if (strcmp(line, "B") == 0 || strcmp(line, "b") == 0) {
    startTest(TestMode::BOTH);
    return;
  }

  char* payload = nullptr;
  if (!verifyAndExtractPayload(line, payload)) return;
  unsigned int sequence = 0;
  float linear = 0.0f;
  float angular = 0.0f;
  if (sscanf(payload, "R1,CMD,%u,%f,%f", &sequence, &linear, &angular) != 3)
    return;
  if (fabsf(linear) < 0.01f && fabsf(angular) < 0.01f) {
    if (testActive) finishTest("ROS_STOP_COMMAND");
    sendAck(static_cast<uint16_t>(sequence), "STOPPED");
    return;
  }
  if (!testFinished && !testActive && linear > 0.05f) {
    if (angular > 0.5f)
      startTest(TestMode::RIGHT, true);
    else if (angular < -0.5f)
      startTest(TestMode::LEFT, true);
    else
      startTest(TestMode::BOTH, true);
  }
  sendAck(static_cast<uint16_t>(sequence), "DIAGNOSTIC");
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
  sendPayload("R1,HELLO,0,active_odom_test,1,DIAGNOSTIC");
  Serial.printf(
      "READY,PWM=%d,left_CPR=%.1f,right_CPR=%.1f,target_rev=%.1f,"
      "single_timeout_ms=%lu,both_timeout_ms=%lu,MOTORS_STOPPED=1\n",
      TEST_PWM, LEFT_CPR, RIGHT_CPR, TARGET_REVOLUTIONS,
      static_cast<unsigned long>(SINGLE_TEST_TIMEOUT_MS),
      static_cast<unsigned long>(BOTH_TEST_TIMEOUT_MS));
}

void loop() {
  pollSerial();
  updateTest();
  sendTelemetry();
}
