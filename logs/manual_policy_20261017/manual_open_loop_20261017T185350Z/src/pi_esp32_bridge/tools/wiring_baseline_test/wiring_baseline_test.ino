#include <Arduino.h>
#include <driver/gpio.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

// Temporary lifted-wheel wiring baseline. The cumulative encoder convention
// is x2: both channels interrupt on CHANGE for observation, but only A edges
// contribute to the count consumed by the current ROS calibration.

namespace {

constexpr uint8_t LEFT_PWM_PIN = 14;
constexpr uint8_t LEFT_IN3_PIN = 18;
constexpr uint8_t LEFT_IN4_PIN = 19;
constexpr uint8_t RIGHT_PWM_PIN = 25;
constexpr uint8_t RIGHT_IN1_PIN = 26;
constexpr uint8_t RIGHT_IN2_PIN = 27;
constexpr uint8_t LEFT_ENCODER_A_PIN = 34;
constexpr uint8_t LEFT_ENCODER_B_PIN = 35;
constexpr uint8_t RIGHT_ENCODER_A_PIN = 32;
constexpr uint8_t RIGHT_ENCODER_B_PIN = 33;

constexpr float LEFT_CPR_X2 = 747.8f;
constexpr float RIGHT_CPR_X2 = 749.2f;
constexpr uint32_t PWM_FREQUENCY_HZ = 1000;
constexpr uint8_t PWM_RESOLUTION_BITS = 8;
constexpr uint32_t SINGLE_RUN_MS = 2000;
constexpr uint32_t BOTH_RUN_MS = 2000;
constexpr uint32_t ABSOLUTE_HARD_TIMEOUT_MS = 3000;
constexpr uint32_t SAMPLE_PERIOD_MS = 100;
constexpr size_t RX_CAPACITY = 48;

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

struct Snapshot {
  int32_t left;
  int32_t right;
  uint32_t leftA;
  uint32_t leftB;
  uint32_t rightA;
  uint32_t rightB;
  uint32_t leftDisc;
  uint32_t rightDisc;
};

enum class Mode : uint8_t { IDLE, LEFT, RIGHT, BOTH };

Mode mode = Mode::IDLE;
bool active = false;
uint8_t activePwm = 0;
uint32_t runStartMs = 0;
uint32_t lastSampleMs = 0;
Snapshot startSnapshot{};
char rxLine[RX_CAPACITY];
size_t rxLength = 0;

inline uint8_t IRAM_ATTR readAB(uint8_t aPin, uint8_t bPin) {
  return (static_cast<uint8_t>(gpio_get_level(static_cast<gpio_num_t>(aPin)))
          << 1) |
         static_cast<uint8_t>(
             gpio_get_level(static_cast<gpio_num_t>(bPin)));
}

void IRAM_ATTR updateEncoder(bool left, bool aEdge) {
  const uint8_t currentAB =
      left ? readAB(LEFT_ENCODER_A_PIN, LEFT_ENCODER_B_PIN)
           : readAB(RIGHT_ENCODER_A_PIN, RIGHT_ENCODER_B_PIN);

  portENTER_CRITICAL_ISR(&encoderMux);
  volatile uint8_t& previousAB = left ? previousLeftAB : previousRightAB;
  if ((previousAB ^ currentAB) == 0x03) {
    if (left)
      ++leftDiscontinuities;
    else
      ++rightDiscontinuities;
  }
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

void IRAM_ATTR leftAIsr() { updateEncoder(true, true); }
void IRAM_ATTR leftBIsr() { updateEncoder(true, false); }
void IRAM_ATTR rightAIsr() { updateEncoder(false, true); }
void IRAM_ATTR rightBIsr() { updateEncoder(false, false); }

Snapshot snapshot() {
  Snapshot result;
  portENTER_CRITICAL(&encoderMux);
  result.left = encoderLeft;
  result.right = encoderRight;
  result.leftA = leftAEdges;
  result.leftB = leftBEdges;
  result.rightA = rightAEdges;
  result.rightB = rightBEdges;
  result.leftDisc = leftDiscontinuities;
  result.rightDisc = rightDiscontinuities;
  portEXIT_CRITICAL(&encoderMux);
  return result;
}

Snapshot delta(const Snapshot& current) {
  return {
      current.left - startSnapshot.left,
      current.right - startSnapshot.right,
      current.leftA - startSnapshot.leftA,
      current.leftB - startSnapshot.leftB,
      current.rightA - startSnapshot.rightA,
      current.rightB - startSnapshot.rightB,
      current.leftDisc - startSnapshot.leftDisc,
      current.rightDisc - startSnapshot.rightDisc,
  };
}

const char* modeText(Mode value) {
  switch (value) {
    case Mode::LEFT: return "LEFT";
    case Mode::RIGHT: return "RIGHT";
    case Mode::BOTH: return "BOTH";
    default: return "IDLE";
  }
}

void stopMotors() {
  analogWrite(LEFT_PWM_PIN, 0);
  analogWrite(RIGHT_PWM_PIN, 0);
  digitalWrite(LEFT_IN3_PIN, LOW);
  digitalWrite(LEFT_IN4_PIN, LOW);
  digitalWrite(RIGHT_IN1_PIN, LOW);
  digitalWrite(RIGHT_IN2_PIN, LOW);
}

void printSample(uint32_t now) {
  const Snapshot d = delta(snapshot());
  Serial.printf(
      "SAMPLE,mode=%s,time_ms=%lu,pwm=%u,left=%ld,right=%ld,left_A=%lu,"
      "left_B=%lu,right_A=%lu,right_B=%lu,left_disc=%lu,right_disc=%lu\n",
      modeText(mode), static_cast<unsigned long>(now - runStartMs), activePwm,
      static_cast<long>(d.left), static_cast<long>(d.right),
      static_cast<unsigned long>(d.leftA), static_cast<unsigned long>(d.leftB),
      static_cast<unsigned long>(d.rightA), static_cast<unsigned long>(d.rightB),
      static_cast<unsigned long>(d.leftDisc),
      static_cast<unsigned long>(d.rightDisc));
}

void finishRun(const char* reason) {
  stopMotors();
  if (!active) return;

  const uint32_t durationMs = millis() - runStartMs;
  const Snapshot d = delta(snapshot());
  const float leftRpm =
      durationMs == 0
          ? 0.0f
          : fabsf(static_cast<float>(d.left)) / LEFT_CPR_X2 * 60000.0f /
                durationMs;
  const float rightRpm =
      durationMs == 0
          ? 0.0f
          : fabsf(static_cast<float>(d.right)) / RIGHT_CPR_X2 * 60000.0f /
                durationMs;
  const float dutyPercent = static_cast<float>(activePwm) * 100.0f / 255.0f;
  active = false;
  Serial.printf(
      "RESULT,mode=%s,pwm=%u,duty_pct=%.2f,freq_hz=%lu,res_bits=%u,"
      "duration_ms=%lu,left=%ld,right=%ld,left_A=%lu,left_B=%lu,right_A=%lu,"
      "right_B=%lu,left_disc=%lu,right_disc=%lu,left_RPM=%.2f,right_RPM=%.2f,"
      "left_dir=LOW/HIGH,right_dir=LOW/HIGH,reason=%s,MOTORS_STOPPED=1\n",
      modeText(mode), activePwm, dutyPercent,
      static_cast<unsigned long>(PWM_FREQUENCY_HZ), PWM_RESOLUTION_BITS,
      static_cast<unsigned long>(durationMs), static_cast<long>(d.left),
      static_cast<long>(d.right), static_cast<unsigned long>(d.leftA),
      static_cast<unsigned long>(d.leftB),
      static_cast<unsigned long>(d.rightA),
      static_cast<unsigned long>(d.rightB),
      static_cast<unsigned long>(d.leftDisc),
      static_cast<unsigned long>(d.rightDisc), leftRpm, rightRpm, reason);
  mode = Mode::IDLE;
}

bool pwmAllowed(unsigned long pwm) {
  return pwm == 110 || pwm == 120 || pwm == 130 || pwm == 140;
}

void startRun(Mode requested, uint8_t pwm) {
  if (active || requested == Mode::IDLE || !pwmAllowed(pwm)) {
    stopMotors();
    Serial.println("ERROR,INVALID_START,MOTORS_STOPPED=1");
    return;
  }

  stopMotors();
  mode = requested;
  activePwm = pwm;
  startSnapshot = snapshot();
  runStartMs = millis();
  lastSampleMs = runStartMs - SAMPLE_PERIOD_MS;
  active = true;

  // Directly verified physical-forward levels for the current wiring.
  if (mode == Mode::LEFT || mode == Mode::BOTH) {
    digitalWrite(LEFT_IN3_PIN, LOW);
    digitalWrite(LEFT_IN4_PIN, HIGH);
    analogWrite(LEFT_PWM_PIN, activePwm);
  }
  if (mode == Mode::RIGHT || mode == Mode::BOTH) {
    digitalWrite(RIGHT_IN1_PIN, LOW);
    digitalWrite(RIGHT_IN2_PIN, HIGH);
    analogWrite(RIGHT_PWM_PIN, activePwm);
  }

  Serial.printf(
      "START,mode=%s,pwm=%u,duty_pct=%.2f,freq_hz=%lu,res_bits=%u,max_ms=%lu,"
      "left_dir=LOW/HIGH,right_dir=LOW/HIGH\n",
      modeText(mode), activePwm,
      static_cast<float>(activePwm) * 100.0f / 255.0f,
      static_cast<unsigned long>(PWM_FREQUENCY_HZ), PWM_RESOLUTION_BITS,
      static_cast<unsigned long>(mode == Mode::BOTH ? BOTH_RUN_MS
                                                    : SINGLE_RUN_MS));
}

void handleLine(char* line) {
  if (strcmp(line, "STOP") == 0) {
    if (active)
      finishRun("STOP_COMMAND");
    else
      stopMotors();
    return;
  }

  char modeChar = '\0';
  unsigned long pwm = 0;
  char extra = '\0';
  if (sscanf(line, "RUN,%c,%lu%c", &modeChar, &pwm, &extra) != 2 ||
      !pwmAllowed(pwm)) {
    if (active) finishRun("SERIAL_ERROR");
    stopMotors();
    Serial.println("ERROR,BAD_COMMAND,MOTORS_STOPPED=1");
    return;
  }
  Mode requested = Mode::IDLE;
  if (modeChar == 'L') requested = Mode::LEFT;
  if (modeChar == 'R') requested = Mode::RIGHT;
  if (modeChar == 'B') requested = Mode::BOTH;
  startRun(requested, static_cast<uint8_t>(pwm));
}

void pollSerial() {
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    if (c == '\n' || c == '\r') {
      if (rxLength > 0) {
        rxLine[rxLength] = '\0';
        handleLine(rxLine);
        rxLength = 0;
      }
    } else if (rxLength + 1 < RX_CAPACITY) {
      rxLine[rxLength++] = c;
    } else {
      rxLength = 0;
      if (active) finishRun("SERIAL_OVERFLOW");
      stopMotors();
      Serial.println("ERROR,SERIAL_OVERFLOW,MOTORS_STOPPED=1");
    }
  }
}

}  // namespace

void setup() {
  pinMode(LEFT_PWM_PIN, OUTPUT);
  pinMode(LEFT_IN3_PIN, OUTPUT);
  pinMode(LEFT_IN4_PIN, OUTPUT);
  pinMode(RIGHT_PWM_PIN, OUTPUT);
  pinMode(RIGHT_IN1_PIN, OUTPUT);
  pinMode(RIGHT_IN2_PIN, OUTPUT);
  analogWriteResolution(LEFT_PWM_PIN, PWM_RESOLUTION_BITS);
  analogWriteFrequency(LEFT_PWM_PIN, PWM_FREQUENCY_HZ);
  analogWriteResolution(RIGHT_PWM_PIN, PWM_RESOLUTION_BITS);
  analogWriteFrequency(RIGHT_PWM_PIN, PWM_FREQUENCY_HZ);
  stopMotors();

  pinMode(LEFT_ENCODER_A_PIN, INPUT);
  pinMode(LEFT_ENCODER_B_PIN, INPUT);
  pinMode(RIGHT_ENCODER_A_PIN, INPUT);
  pinMode(RIGHT_ENCODER_B_PIN, INPUT);
  previousLeftAB = readAB(LEFT_ENCODER_A_PIN, LEFT_ENCODER_B_PIN);
  previousRightAB = readAB(RIGHT_ENCODER_A_PIN, RIGHT_ENCODER_B_PIN);
  attachInterrupt(digitalPinToInterrupt(LEFT_ENCODER_A_PIN), leftAIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(LEFT_ENCODER_B_PIN), leftBIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(RIGHT_ENCODER_A_PIN), rightAIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(RIGHT_ENCODER_B_PIN), rightBIsr, CHANGE);

  Serial.begin(115200);
  delay(250);
  Serial.println(
      "READY,wiring_baseline_test,pwm_allowed=110/120/130/140,freq_hz=10000,"
      "res_bits=8,decoder=x2_A_only,MOTORS_STOPPED=1");
}

void loop() {
  pollSerial();
  if (!active) {
    stopMotors();
    return;
  }

  const uint32_t now = millis();
  if (now - lastSampleMs >= SAMPLE_PERIOD_MS) {
    lastSampleMs = now;
    printSample(now);
  }

  const uint32_t requestedRunMs =
      mode == Mode::BOTH ? BOTH_RUN_MS : SINGLE_RUN_MS;
  const uint32_t elapsedMs = now - runStartMs;
  if (elapsedMs >= requestedRunMs || elapsedMs >= ABSOLUTE_HARD_TIMEOUT_MS) {
    finishRun("HARD_TIMEOUT");
  }
}
