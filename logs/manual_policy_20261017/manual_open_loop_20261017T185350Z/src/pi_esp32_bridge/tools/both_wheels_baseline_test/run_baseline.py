#!/usr/bin/env python3
import argparse
import re
import sys
import time

import serial


RESULT_RE = re.compile(r"^RESULT,")


def parse_result(line):
    values = {}
    for field in line.strip().split(",")[1:]:
        if "=" in field:
            key, value = field.split("=", 1)
            values[key] = value
    return values


def run_once(port, command, label, expected_ms):
    print(f"HOST_START,{label}", flush=True)
    port.write((command + "\n").encode())
    deadline = time.monotonic() + expected_ms / 1000.0 + 4.0
    while time.monotonic() < deadline:
        raw = port.readline()
        if not raw:
            continue
        line = raw.decode(errors="replace").strip()
        if line:
            print(line, flush=True)
        if RESULT_RE.match(line):
            port.write(b"S\n")
            return parse_result(line)
    port.write(b"S\n")
    raise RuntimeError(f"No RESULT received for {label}")


def selected_channel_present(result, mode):
    if result.get("reason") != "HARD_TIMEOUT":
        return False
    if mode in ("LEFT", "BOTH"):
        if int(result.get("left", "0")) <= 0:
            return False
        if int(result.get("left_A", "0")) == 0 or int(
            result.get("left_B", "0")
        ) == 0:
            return False
    if mode in ("RIGHT", "BOTH"):
        if int(result.get("right", "0")) >= 0:
            return False
        if int(result.get("right_A", "0")) == 0 or int(
            result.get("right_B", "0")
        ) == 0:
            return False
    return True


def clean_pass(result, mode):
    return (
        selected_channel_present(result, mode)
        and int(result.get("left_disc", "-1")) == 0
        and int(result.get("right_disc", "-1")) == 0
    )


def cooldown(seconds=2.1):
    print(f"HOST_COOLDOWN,{seconds:.1f}s,MOTORS_STOPPED", flush=True)
    time.sleep(seconds)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default="/dev/ttyUSB0")
    args = parser.parse_args()

    with serial.Serial(args.port, 115200, timeout=0.25) as port:
        time.sleep(1.0)
        port.reset_input_buffer()
        port.write(b"S\n")
        time.sleep(0.2)

        sequence = [("L", "LEFT", 2000), ("R", "RIGHT", 2000)]
        results = []
        for command, label, duration in sequence:
            result = run_once(port, command, label, duration)
            results.append((label, result))
            if not selected_channel_present(result, label):
                print(f"HOST_ABORT,{label},selected channel failed", flush=True)
                return 2
            cooldown()

        for run in range(1, 4):
            label = f"BOTH_{run}"
            result = run_once(port, "B", label, 3000)
            results.append((label, result))
            if not selected_channel_present(result, "BOTH"):
                print(f"HOST_ABORT,{label},selected channels failed", flush=True)
                return 2
            if not clean_pass(result, "BOTH"):
                print(f"HOST_STOP_REPEATS,{label},not a clean pass", flush=True)
                break
            if run != 3:
                cooldown()

        port.write(b"S\n")
        all_clean = all(
            clean_pass(result, "BOTH" if label.startswith("BOTH") else label)
            for label, result in results
        )
        print(
            f"HOST_COMPLETE,runs={len(results)},all_clean={int(all_clean)},MOTORS_STOPPED",
            flush=True,
        )
    return 0 if all_clean else 2


if __name__ == "__main__":
    sys.exit(main())
