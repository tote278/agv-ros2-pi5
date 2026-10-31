#!/usr/bin/env python3

import serial
import time
import sys

PORT = "/dev/ttyUSB0"
BAUD = 115200


def read_tel(ser, timeout=5.0):
    deadline = time.time() + timeout

    while time.time() < deadline:
        line = ser.readline().decode(errors="ignore").strip()

        if not line:
            continue

        if not line.startswith("$R1,TEL,"):
            print("OTHER:", line)
            continue

        payload = line.split("*", 1)[0]
        parts = payload.split(",")

        if len(parts) < 6:
            print("BAD TEL:", line)
            continue

        try:
            left = int(parts[4])
            right = int(parts[5])
            return left, right, line
        except ValueError:
            print("BAD NUMBER:", line)

    return None


def main():
    wheel = input("Wheel [L/R]: ").strip().upper()

    if wheel not in ("L", "R"):
        print("ERROR: choose L or R")
        return 1

    try:
        turns = int(input("Physical revolutions: ").strip())
    except ValueError:
        print("ERROR: invalid revolution count")
        return 1

    if turns <= 0:
        print("ERROR: revolutions must be > 0")
        return 1

    try:
        ser = serial.Serial(PORT, BAUD, timeout=0.5)
    except Exception as e:
        print("ERROR opening serial:", e)
        return 1

    print(f"\nConnected to {PORT} @ {BAUD}")
    time.sleep(2.0)
    ser.reset_input_buffer()

    start = read_tel(ser)

    if start is None:
        print("ERROR: no telemetry received")
        ser.close()
        return 1

    l0, r0, _ = start

    print("\n===== START =====")
    print("left :", l0)
    print("right:", r0)

    if wheel == "L":
        print(f"\nRotate LEFT wheel exactly {turns} physical revolutions FORWARD.")
    else:
        print(f"\nRotate RIGHT wheel exactly {turns} physical revolutions FORWARD.")

    input("Press ENTER when complete... ")

    time.sleep(0.3)
    ser.reset_input_buffer()

    end = read_tel(ser)

    if end is None:
        print("ERROR: telemetry lost")
        ser.close()
        return 1

    l1, r1, _ = end

    d_l = l1 - l0
    d_r = r1 - r0

    print("\n===== RESULT =====")
    print("left start :", l0)
    print("left end   :", l1)
    print("right start:", r0)
    print("right end  :", r1)
    print()
    print("delta_left :", d_l)
    print("delta_right:", d_r)

    if wheel == "L":
        delta = d_l
    else:
        delta = d_r

    cpr = abs(delta) / turns

    print()
    print(f"{wheel} CPR = {cpr:.3f}")
    print(
        f"{wheel} forward sign = "
        + ("POSITIVE" if delta > 0 else "NEGATIVE" if delta < 0 else "ZERO")
    )

    ser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())