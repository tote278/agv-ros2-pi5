#include <Arduino.h>

// ================= PIN MAP =================

// LEFT MOTOR
constexpr uint8_t L_PWM = 14;
constexpr uint8_t L_IN1 = 18;
constexpr uint8_t L_IN2 = 19;

// RIGHT MOTOR
constexpr uint8_t R_PWM = 25;
constexpr uint8_t R_IN1 = 26;
constexpr uint8_t R_IN2 = 27;

// ENCODERS
constexpr uint8_t L_A = 34;
constexpr uint8_t L_B = 35;

constexpr uint8_t R_A = 32;
constexpr uint8_t R_B = 33;

// ================= TEST =================

constexpr int PWM_TEST = 100;

constexpr float CPR_L = 747.8f;
constexpr float CPR_R = 749.2f;

constexpr float TARGET_REV = 10.0f;

constexpr uint32_t EDGE_TIMEOUT_MS = 800;
constexpr uint32_t HARD_TIMEOUT_MS = 15000;

volatile int32_t encL = 0;
volatile int32_t encR = 0;

volatile uint32_t edgeLA = 0;
volatile uint32_t edgeLB = 0;
volatile uint32_t edgeRA = 0;
volatile uint32_t edgeRB = 0;


// ================= ENCODER ISR =================

void IRAM_ATTR isrLA()
{
    bool a = digitalRead(L_A);
    bool b = digitalRead(L_B);

    edgeLA++;

    encL += (a == b) ? 1 : -1;
}

void IRAM_ATTR isrLB()
{
    edgeLB++;
}

void IRAM_ATTR isrRA()
{
    bool a = digitalRead(R_A);
    bool b = digitalRead(R_B);

    edgeRA++;

    encR += (a == b) ? 1 : -1;
}

void IRAM_ATTR isrRB()
{
    edgeRB++;
}


// ================= MOTOR =================

void stopMotors()
{
    analogWrite(L_PWM, 0);
    analogWrite(R_PWM, 0);

    digitalWrite(L_IN1, LOW);
    digitalWrite(L_IN2, LOW);

    digitalWrite(R_IN1, LOW);
    digitalWrite(R_IN2, LOW);
}


void startLeft()
{
    digitalWrite(L_IN1, LOW);
    digitalWrite(L_IN2, HIGH);

    analogWrite(L_PWM, PWM_TEST);
}


void startRight()
{
    digitalWrite(R_IN1, LOW);
    digitalWrite(R_IN2, HIGH);

    analogWrite(R_PWM, PWM_TEST);
}


// ================= RESET =================

void resetLeft()
{
    noInterrupts();

    encL = 0;
    edgeLA = 0;
    edgeLB = 0;

    interrupts();
}

void resetRight()
{
    noInterrupts();

    encR = 0;
    edgeRA = 0;
    edgeRB = 0;

    interrupts();
}


// ================= TEST LEFT =================

void testLeft()
{
    resetLeft();

    const int32_t target =
        lroundf(CPR_L * TARGET_REV);

    Serial.println();
    Serial.println("===== LEFT AUTO TEST =====");
    Serial.printf("PWM=%d\n", PWM_TEST);
    Serial.printf("Target=%ld counts\n", (long)target);

    delay(2000);

    uint32_t start = millis();
    uint32_t lastPrint = 0;

    startLeft();

    String reason = "UNKNOWN";

    while (true)
    {
        int32_t count;
        uint32_t a;
        uint32_t b;

        noInterrupts();
        count = encL;
        a = edgeLA;
        b = edgeLB;
        interrupts();

        uint32_t elapsed = millis() - start;

        if (abs(count) >= target)
        {
            reason = "TARGET_REACHED";
            break;
        }

        if (elapsed > EDGE_TIMEOUT_MS)
        {
            if (a == 0 && b == 0)
            {
                reason = "NO_ENCODER";
                break;
            }

            if (a == 0)
            {
                reason = "A_CHANNEL_FAIL";
                break;
            }

            if (b == 0)
            {
                reason = "B_CHANNEL_FAIL";
                break;
            }
        }

        if (elapsed > HARD_TIMEOUT_MS)
        {
            reason = "TIMEOUT";
            break;
        }

        if (millis() - lastPrint >= 100)
        {
            lastPrint = millis();

            Serial.printf(
                "L count=%ld rev=%.3f A=%lu B=%lu\n",
                (long)count,
                fabs((float)count) / CPR_L,
                (unsigned long)a,
                (unsigned long)b
            );
        }

        delay(2);
    }

    stopMotors();

    uint32_t elapsed = millis() - start;

    Serial.println("----- LEFT RESULT -----");
    Serial.printf("count=%ld\n", (long)encL);
    Serial.printf("A_edges=%lu\n", (unsigned long)edgeLA);
    Serial.printf("B_edges=%lu\n", (unsigned long)edgeLB);
    Serial.printf(
        "revolutions=%.4f\n",
        fabs((float)encL) / CPR_L
    );

    Serial.printf(
        "RPM=%.2f\n",
        (fabs((float)encL) / CPR_L) /
        (elapsed / 1000.0f) * 60.0f
    );

    Serial.printf("reason=%s\n", reason.c_str());
    Serial.println("MOTOR STOPPED");
}


// ================= TEST RIGHT =================

void testRight()
{
    resetRight();

    const int32_t target =
        lroundf(CPR_R * TARGET_REV);

    Serial.println();
    Serial.println("===== RIGHT AUTO TEST =====");
    Serial.printf("PWM=%d\n", PWM_TEST);
    Serial.printf("Target=%ld counts\n", (long)target);

    delay(2000);

    uint32_t start = millis();
    uint32_t lastPrint = 0;

    startRight();

    String reason = "UNKNOWN";

    while (true)
    {
        int32_t count;
        uint32_t a;
        uint32_t b;

        noInterrupts();
        count = encR;
        a = edgeRA;
        b = edgeRB;
        interrupts();

        uint32_t elapsed = millis() - start;

        if (abs(count) >= target)
        {
            reason = "TARGET_REACHED";
            break;
        }

        if (elapsed > EDGE_TIMEOUT_MS)
        {
            if (a == 0 && b == 0)
            {
                reason = "NO_ENCODER";
                break;
            }

            if (a == 0)
            {
                reason = "A_CHANNEL_FAIL";
                break;
            }

            if (b == 0)
            {
                reason = "B_CHANNEL_FAIL";
                break;
            }
        }

        if (elapsed > HARD_TIMEOUT_MS)
        {
            reason = "TIMEOUT";
            break;
        }

        if (millis() - lastPrint >= 100)
        {
            lastPrint = millis();

            Serial.printf(
                "R count=%ld rev=%.3f A=%lu B=%lu\n",
                (long)count,
                fabs((float)count) / CPR_R,
                (unsigned long)a,
                (unsigned long)b
            );
        }

        delay(2);
    }

    stopMotors();

    uint32_t elapsed = millis() - start;

    Serial.println("----- RIGHT RESULT -----");
    Serial.printf("count=%ld\n", (long)encR);
    Serial.printf("A_edges=%lu\n", (unsigned long)edgeRA);
    Serial.printf("B_edges=%lu\n", (unsigned long)edgeRB);
    Serial.printf(
        "revolutions=%.4f\n",
        fabs((float)encR) / CPR_R
    );

    Serial.printf(
        "RPM=%.2f\n",
        (fabs((float)encR) / CPR_R) /
        (elapsed / 1000.0f) * 60.0f
    );

    Serial.printf("reason=%s\n", reason.c_str());
    Serial.println("MOTOR STOPPED");
}


// ================= SETUP =================

void setup()
{
    Serial.begin(115200);
    delay(1500);

    pinMode(L_PWM, OUTPUT);
    pinMode(L_IN1, OUTPUT);
    pinMode(L_IN2, OUTPUT);

    pinMode(R_PWM, OUTPUT);
    pinMode(R_IN1, OUTPUT);
    pinMode(R_IN2, OUTPUT);

    stopMotors();

    pinMode(L_A, INPUT);
    pinMode(L_B, INPUT);

    pinMode(R_A, INPUT);
    pinMode(R_B, INPUT);

    attachInterrupt(
        digitalPinToInterrupt(L_A),
        isrLA,
        CHANGE
    );

    attachInterrupt(
        digitalPinToInterrupt(L_B),
        isrLB,
        CHANGE
    );

    attachInterrupt(
        digitalPinToInterrupt(R_A),
        isrRA,
        CHANGE
    );

    attachInterrupt(
        digitalPinToInterrupt(R_B),
        isrRB,
        CHANGE
    );

    Serial.println();
    Serial.println("==============================");
    Serial.println("AGV ENCODER AUTO TEST");
    Serial.println("PWM = 100");
    Serial.println("L = test LEFT 10 rev");
    Serial.println("R = test RIGHT 10 rev");
    Serial.println("==============================");
}


void loop()
{
    if (!Serial.available())
        return;

    char c = Serial.read();

    if (c == 'L' || c == 'l')
        testLeft();

    if (c == 'R' || c == 'r')
        testRight();
}