"""Read existing ROS sonar log and HTTP GET only; never ROS/serial commands."""
import collections
import datetime
import hashlib
import json
import statistics
import urllib.request
from pathlib import Path

folder = Path(__file__).resolve().parent
destination = folder / "left_critical_20261012_1204.json"
if destination.exists():
    raise SystemExit("Refuse overwrite")
blob = (folder / "static_sonar_ros.jsonl").read_bytes()
rows = []
for line in blob.splitlines():
    try:
        item = json.loads(line)
    except json.JSONDecodeError:
        continue  # possible partial final line from the still-running observer
    if item["kind"] == "guard":
        rows.append(item)
baseline = [r for r in rows if r["utc"] < "2026-10-12T12:01:00"]
critical = [r for r in rows if "2026-10-12T12:01:44" <= r["utc"] < "2026-10-12T12:02:04"]

def summarize(window):
    result = {"n": len(window), "first_utc": window[0]["utc"],
              "last_utc": window[-1]["utc"],
              "all_blocked": all(r["value"]["blocked"] for r in window),
              "all_age_verified": all(r["value"]["measurement_age_verified"] for r in window)}
    for channel in ("left", "center", "right"):
        values = [r["value"]["channels"][channel] for r in window]
        distances = [v["distance_m"] for v in values if v["distance_m"] is not None]
        result[channel] = {"min_m": min(distances), "median_m": statistics.median(distances),
                           "max_m": max(distances), "max_age_sec": max(v["age_sec"] for v in values),
                           "states": dict(collections.Counter(v["state"] for v in values)),
                           "source_states": dict(collections.Counter(v["source_state"] for v in values))}
    return result

with urllib.request.urlopen("http://127.0.0.1:8765/api/v1/status", timeout=4) as response:
    web = json.load(response)
receipt = {
    "captured_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "operator_confirmation": "ĐÃ ĐẶT LEFT <5CM (exact placement time not recorded)",
    "source_log": "static_sonar_ros.jsonl",
    "source_prefix_bytes": len(blob), "source_prefix_sha256": hashlib.sha256(blob).hexdigest(),
    "first_left_danger_utc": next(r["utc"] for r in rows if r["value"]["channels"]["left"]["state"] == "DANGER"),
    "baseline": summarize(baseline), "critical_20s": summarize(critical),
    "critical_guard_records": critical,
    "web_read_only": {"ultrasonic": web["ultrasonic"], "armed": web["control"]["armed"],
                      "active_goal": web["active_goal"], "command_state": web["command_state"],
                      "safety_stop": web["safety_stop"],
                      "pwm_left": web["esp32"]["telemetry"]["pwm_left"],
                      "pwm_right": web["esp32"]["telemetry"]["pwm_right"]},
    "conclusion": "LEFT_STATIC_DANGER_OBSERVED; CENTER/RIGHT independent physical tests pending",
    "limitations": ["No exact physical target distance/calibration proof", "No motion or braking test",
                    "Guard already BLOCKED by commissioning and early-stop before target",
                    "Neighbor response source/beam overlap not established"]}
assert len(critical) == 80
assert receipt["critical_20s"]["left"]["states"] == {"DANGER": 80}
assert receipt["critical_20s"]["all_blocked"]
assert not receipt["web_read_only"]["armed"]
assert receipt["web_read_only"]["active_goal"] is None
with destination.open("x") as output:
    json.dump(receipt, output, ensure_ascii=False, indent=2, allow_nan=False)
print(json.dumps({key: receipt[key] for key in ("captured_utc", "first_left_danger_utc", "baseline", "critical_20s", "conclusion")}, ensure_ascii=False, indent=2))
