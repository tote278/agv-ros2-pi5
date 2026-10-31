"""ROS-free diagnostic state machine; all physical writes go through one gate."""
import csv
import json
import math
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

MAX_SPEED = 0.10
MAX_ANGULAR = 0.30
MAX_RUN = 5.0
HEARTBEAT_TIMEOUT = 0.35
WATCHDOG_ACK_TIMEOUT = 0.30
FRESH_TIMEOUT = 1.0
DISCONTINUITY = 100  # Diagnostic only; never writes any robot parameter.
SAMPLE_FIELDS = ["timestamp", "encoder_left_raw", "encoder_right_raw", "delta_left",
                 "delta_right", "rpm_left", "rpm_right", "pwm_left", "pwm_right",
                 "linear_x", "angular_z", "esp32_safety"]
EVENT_FIELDS = ["timestamp", "side", "prev", "current", "delta", "rpm", "pwm", "command"]


def utc_stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def wheel(raw=None):
    return dict(raw=raw, start=raw, delta=0, ticks_s=0.0, rpm=None, pwm=None,
                min=raw, max=raw, span=0, changes=0, max_positive=0, max_negative=0,
                discontinuities=0, reversals=0, direction="STILL", health="NORMAL",
                last_direction=0, last_at=None, rpm_at=None, pwm_at=None,
                warning_at=None, rpm_sum=0.0, rpm_n=0)


class DiagnosticEngine:
    """Adapter: refresh(), ensure_publisher(), publish(linear, angular).

    Startup/idle/read-only never publishes, including ZERO. Once this tool owns
    motion, emergency ZERO is allowed even if a conflicting publisher appears.
    No claim of atomic arbitration across independent DDS publishers is made.
    """
    def __init__(self, adapter, log_root, clock=time.monotonic):
        self.adapter = adapter
        self.clock = clock
        self.lock = threading.RLock()
        self.log_root = Path(log_root)
        self.wheels = {s: wheel() for s in ("left", "right")}
        self.events = deque(maxlen=2000)
        self.event_id = 0
        self.ros = dict(connected=False, bridge=False, conflicts=[], publisher=False,
                        graph_at=None, duplicate_node=False)
        self.safety = None
        self.safety_at = None
        self.mapping_pwm = None
        self.odom = None
        self.observed_command = dict(linear_x=0.0, angular_z=0.0)
        self.command = dict(linear_x=0.0, angular_z=0.0)
        self.bench = False
        self.confirmed = False
        self.owner = None
        self.heartbeat_at = None
        self.deadman = False
        self.require_release = False
        self.run_started = None
        self.pending_command = None
        self.last_run = 0.0
        self.last_reason = "MOTOR LOCKED"
        self.fatal = None
        self.post_stop = None
        self.post_total = {s: 0 for s in self.wheels}
        self.stationary = None
        self.recording = False
        self.session_dir = None
        self.sample_file = self.event_file = None
        self.sample_writer = self.event_writer = None
        self.sample_count = 0
        self.logged_raw = {s: None for s in self.wheels}
        self.publish_count = 0
        self.nonzero_count = 0
        self.started_at = utc_stamp()

    def refresh(self):
        try:
            graph = self.adapter.refresh()
            with self.lock:
                self.ros.update(graph, graph_at=self.clock())
        except Exception as exc:
            self.fail(f"ROS GRAPH ERROR: {exc}")

    def fresh(self, at):
        return at is not None and self.clock() - at <= FRESH_TIMEOUT

    def bridge_live(self):
        return (self.ros["connected"] and self.fresh(self.ros["graph_at"])
                and self.ros["bridge"] and all(self.fresh(w["last_at"]) for w in self.wheels.values()))

    def gate_reason(self):
        if self.fatal:
            return self.fatal
        if not self.ros["connected"] or not self.fresh(self.ros["graph_at"]):
            return "ROS DISCONNECTED"
        if self.ros["conflicts"] or self.ros["duplicate_node"]:
            return "CMD_VEL CONFLICT"
        if not self.bridge_live():
            return "BRIDGE OFFLINE"
        if not self.fresh(self.safety_at):
            return "ESP32 SAFETY UNAVAILABLE"
        if self.safety:
            # Current firmware's Bool is its no-command watchdog. Idle STOP
            # is expected, but nonzero requires a fresh ZERO acknowledgement.
            if self.deadman and self.pending_command is None:
                return "ESP32 SAFETY STOP"
            if not self.deadman and any(not self.stopped_wheel(s) for s in self.wheels):
                return "ESP32 STOP WITH WHEEL MOTION / STALE RPM-PWM"
        if self.stationary and self.stationary["status"] == "RUNNING":
            return "STATIONARY TEST ACTIVE"
        return None

    def arm(self, client, bench, confirmed):
        with self.lock:
            if self.owner and self.owner != client:
                raise ValueError("BENCH OWNED BY ANOTHER BROWSER")
            if bench is not True or confirmed is not True:
                self.disarm("MOTOR LOCKED")
                return
            self.refresh()
            reason = self.gate_reason()
            if reason:
                raise ValueError(reason)
            if self.deadman:
                raise ValueError("RELEASE DEADMAN BEFORE ARMING")
            self.adapter.ensure_publisher()
            self.refresh()  # Include our publisher and re-check foreign endpoints.
            reason = self.gate_reason()
            if reason:
                raise ValueError(reason)
            self.bench = self.confirmed = True
            if self.owner != client:
                self.require_release = False  # New explicit arm requires a new press, never replay.
            self.owner = client
            self.heartbeat_at = self.clock()
            self.last_reason = "ARMED — HOLD DEADMAN"

    def heartbeat(self, client):
        with self.lock:
            if self.owner == client:
                self.heartbeat_at = self.clock()

    def _publish(self, linear, angular):
        self.adapter.publish(linear, angular)
        self.publish_count += 1
        if linear or angular:
            self.nonzero_count += 1
        self.command = dict(linear_x=linear, angular_z=angular)

    def press(self, client, linear, angular=0.0):
        with self.lock:
            if self.owner != client or not self.bench or not self.confirmed:
                raise ValueError("BENCH MODE + WHEELS-OFF CONFIRMATION REQUIRED")
            reason = self.gate_reason()
            if reason:
                self.disarm(reason)
                raise ValueError(reason)
            if self.heartbeat_at is None or self.clock() - self.heartbeat_at > HEARTBEAT_TIMEOUT:
                self.disarm("HEARTBEAT TIMEOUT")
                raise ValueError("HEARTBEAT TIMEOUT")
            if self.require_release:
                raise ValueError("RELEASE DEADMAN; NO COMMAND REPLAY")
            linear, angular = float(linear), float(angular)
            if not math.isfinite(linear) or not math.isfinite(angular):
                raise ValueError("NON-FINITE COMMAND")
            linear = max(-MAX_SPEED, min(MAX_SPEED, linear))
            angular = max(-MAX_ANGULAR, min(MAX_ANGULAR, angular))
            # A differential test is pure rotation only, not a combined faster wheel command.
            if linear and angular:
                raise ValueError("COMBINED LINEAR/ANGULAR COMMAND NOT ALLOWED")
            if self.deadman:
                raise ValueError("DEADMAN ALREADY HELD; RELEASE FIRST")
            if not linear and not angular:
                raise ValueError("SELECT A NONZERO PRESET")
            if self.post_stop and self.post_stop["status"] == "RUNNING":
                self.post_stop["status"] = "INTERRUPTED BY NEW RUN"
            self.deadman = True
            self.run_started = self.clock()
            try:
                if self.safety:
                    self.pending_command = dict(linear=linear, angular=angular)
                    self._publish(0.0, 0.0)  # Only while the confirmed deadman is held.
                else:
                    self._publish(linear, angular)
            except Exception as exc:
                self.fail(f"PUBLISH ERROR: {exc}")
                raise ValueError("PUBLISH FAILED; MOTOR LOCKED") from exc
            self.last_reason = "WAITING ESP32 ZERO ACK" if self.pending_command else "RUNNING"

    def release(self, client):
        with self.lock:
            if self.owner == client and (self.deadman or self.require_release):
                self.stop("DEADMAN RELEASE", monitor=self.deadman)
                self.require_release = False

    def stop(self, reason="OPERATOR STOP", monitor=True):
        with self.lock:
            moving = self.deadman or any(self.command.values())
            self.deadman = False
            if self.run_started is not None:
                self.last_run = min(MAX_RUN, self.clock() - self.run_started)
            self.run_started = None
            self.pending_command = None
            self.last_reason = reason
            self.require_release = moving or self.require_release
            explicit_armed_stop = reason == "OPERATOR STOP" and self.bench and not self.gate_reason()
            if moving or explicit_armed_stop:
                # Attempt emergency ZERO even when graph/ROS fail. The bridge's own
                # 0.5s command timeout remains the fallback for process/power loss.
                try:
                    self._publish(0.0, 0.0)
                except Exception as exc:
                    self.fatal = f"ZERO DELIVERY FAILED: {exc}"
                    self.command = dict(linear_x=0.0, angular_z=0.0)
            if monitor:
                self.begin_post_stop(reason)

    def disarm(self, reason):
        with self.lock:
            self.stop(reason, monitor=self.deadman)
            self.bench = self.confirmed = False
            self.owner = None
            self.heartbeat_at = None

    def disconnect(self, client):
        with self.lock:
            if client == self.owner:
                self.disarm("WS DISCONNECT")

    def fail(self, reason):
        with self.lock:
            self.fatal = reason
            self.ros["connected"] = False
            self.disarm(reason)
            if self.stationary and self.stationary["status"] == "RUNNING":
                self.stationary["invalid"] = reason

    def tick(self):
        with self.lock:
            now = self.clock()
            if self.bench:
                reason = self.gate_reason()
                if reason:
                    self.disarm(reason)
                elif self.heartbeat_at is None or now - self.heartbeat_at > HEARTBEAT_TIMEOUT:
                    self.disarm("HEARTBEAT TIMEOUT")
                elif self.deadman and now - self.run_started >= MAX_RUN:
                    self.stop("MAX RUN 5 s", monitor=True)
                elif self.deadman:
                    try:
                        if self.pending_command:
                            if not self.safety:
                                desired = self.pending_command
                                self.pending_command = None
                                self._publish(**desired)
                                self.last_reason = "RUNNING"
                            elif now - self.run_started >= WATCHDOG_ACK_TIMEOUT:
                                self.disarm("ESP32 ZERO ACK TIMEOUT")
                            else:
                                self._publish(0.0, 0.0)
                        else:
                            self._publish(**self._command_args())
                    except Exception as exc:
                        self.fail(f"PUBLISH ERROR: {exc}")
            if self.post_stop and self.post_stop["status"] == "RUNNING":
                if not self.bridge_live():
                    self.post_stop["invalid"] = "TELEMETRY LOST"
                if now >= self.post_stop["until"]:
                    self.post_stop["status"] = "COMPLETE" if not self.post_stop["invalid"] else "INVALID"
            if self.stationary and self.stationary["status"] == "RUNNING":
                t = self.stationary
                if not self.bridge_live() or not self.ros["connected"]:
                    t["invalid"] = "TELEMETRY / ROS LOST"
                if self.safety is None or not self.fresh(self.safety_at):
                    t["invalid"] = "SAFETY TELEMETRY LOST"
                if any(self.observed_command.values()):
                    t["invalid"] = "EXTERNAL CMD_VEL DURING TEST"
                if any(not self.stopped_wheel(s) for s in self.wheels):
                    t["invalid"] = "WHEEL MOTION / RPM-PWM UNAVAILABLE"
                if now >= t["until"]:
                    t["status"] = "PASS" if not t["invalid"] and all(v["changes"] == 0 for v in t["wheels"].values()) else "FAIL"

    def _command_args(self):
        return {"linear": self.command["linear_x"], "angular": self.command["angular_z"]}

    def stopped_wheel(self, side):
        w = self.wheels[side]
        return (self.fresh(w["rpm_at"]) and self.fresh(w["pwm_at"])
                and abs(w["rpm"] or 0) < 0.1 and w["pwm"] == 0)

    def begin_post_stop(self, reason):
        if self.post_stop and self.post_stop["status"] == "RUNNING":
            return  # Repeated STOP must not erase the important first baseline.
        now = self.clock()
        self.post_stop = dict(status="RUNNING", reason=reason, started=now, until=now + 10,
                              invalid=None, wheels={s: dict(start=w["raw"], end=w["raw"],
                              delta=0, ticks=0, false_ticks=0, changes=0) for s, w in self.wheels.items()})

    def start_stationary(self, seconds):
        with self.lock:
            if seconds not in (30, 60):
                raise ValueError("DURATION MUST BE 30 OR 60")
            if self.bench or self.deadman:
                raise ValueError("LOCK MOTOR / DISABLE BENCH FIRST")
            if not self.bridge_live() or not self.ros["connected"]:
                raise ValueError("BRIDGE OFFLINE")
            if any(self.observed_command.values()) or any(not self.stopped_wheel(s) for s in self.wheels):
                raise ValueError("WHEELS MUST BE STOPPED; RPM/PWM MUST BE FRESH")
            if self.stationary and self.stationary["status"] == "RUNNING":
                raise ValueError("STATIONARY TEST ALREADY RUNNING")
            self.stationary = dict(status="RUNNING", seconds=seconds, until=self.clock() + seconds,
                                   invalid=None, wheels={s: dict(start=w["raw"], end=w["raw"],
                                   min=w["raw"], max=w["raw"], span=0, changes=0,
                                   discontinuities=0) for s, w in self.wheels.items()})

    def value(self, side, metric, value):
        with self.lock:
            if isinstance(value, float) and not math.isfinite(value):
                return
            w = self.wheels[side]
            w[metric] = value
            w[metric + "_at"] = self.clock()
            if metric == "rpm":
                w["rpm_sum"] += abs(value)
                w["rpm_n"] += 1

    def safety_value(self, value):
        with self.lock:
            self.safety = bool(value)
            self.safety_at = self.clock()
            if self.safety and self.deadman and self.pending_command is None:
                self.disarm("ESP32 SAFETY STOP")

    def observe_command(self, linear, angular):
        with self.lock:
            self.observed_command = dict(linear_x=linear, angular_z=angular)

    def add_event(self, side, prev, raw, delta, kind):
        w = self.wheels[side]
        self.event_id += 1
        event = dict(id=self.event_id, timestamp=utc_stamp(), side=side, prev=prev,
                     current=raw, delta=delta, rpm=w["rpm"], pwm=w["pwm"],
                     command=json.dumps(self.observed_command, separators=(",", ":")), kind=kind)
        self.events.append(event)
        if self.recording:
            self.event_writer.writerow({k: event[k] for k in EVENT_FIELDS})
            self.event_file.flush()

    def raw(self, side, raw):
        with self.lock:
            now = self.clock()
            w = self.wheels[side]
            prev = w["raw"]
            dt = now - w["last_at"] if w["last_at"] is not None else None
            delta = 0 if prev is None else raw - prev
            w.update(raw=raw, delta=delta, last_at=now,
                     ticks_s=delta / dt if dt and dt > 0 else 0.0,
                     direction="POSITIVE" if delta > 0 else "NEGATIVE" if delta < 0 else "STILL")
            if w["start"] is None:
                w["start"] = raw
            w["min"] = raw if w["min"] is None else min(raw, w["min"])
            w["max"] = raw if w["max"] is None else max(raw, w["max"])
            w["span"] = w["max"] - w["min"]
            w["max_positive"] = max(w["max_positive"], delta)
            w["max_negative"] = min(w["max_negative"], delta)
            if delta:
                w["changes"] += 1
                direction = 1 if delta > 0 else -1
                if w["last_direction"] and w["last_direction"] != direction:
                    w["reversals"] += 1
                    if self.deadman:
                        w["warning_at"] = now
                        w["health"] = "WARNING"
                        self.add_event(side, prev, raw, delta, "RAW REVERSAL (OBSERVATION)")
                w["last_direction"] = direction
            if abs(delta) > DISCONTINUITY:
                w["discontinuities"] += 1
                w["warning_at"] = now
                w["health"] = "DISCONTINUITY"
                self.add_event(side, prev, raw, delta, "DISCONTINUITY")
            p = self.post_stop
            if p and p["status"] == "RUNNING" and now <= p["until"]:
                v = p["wheels"][side]
                v["end"] = raw
                if v["start"] is None:
                    p["invalid"] = "NO START SAMPLE"
                else:
                    v["delta"] = raw - v["start"]
                v["ticks"] += abs(delta)
                v["changes"] += int(delta != 0)
                self.post_total[side] += abs(delta)
                # Do not call mechanical coast-down an encoder fault. Fresh zero
                # RPM + zero PWM and 0.5s settling required for the false-tick flag.
                if delta and now - p["started"] >= 0.5 and self.stopped_wheel(side):
                    v["false_ticks"] += abs(delta)
                    w["warning_at"] = now
                    if abs(delta) <= DISCONTINUITY:
                        w["health"] = "WARNING"
                    self.add_event(side, prev, raw, delta, "FALSE TICKS AFTER STOP")
            t = self.stationary
            if t and t["status"] == "RUNNING" and now <= t["until"]:
                v = t["wheels"][side]
                v.update(end=raw, min=min(v["min"], raw), max=max(v["max"], raw))
                v["span"] = v["max"] - v["min"]
                v["changes"] += int(delta != 0)
                v["discontinuities"] += int(abs(delta) > DISCONTINUITY)
                if delta and abs(delta) <= DISCONTINUITY:
                    w["warning_at"] = now
                    w["health"] = "WARNING"
                    self.add_event(side, prev, raw, delta, "STATIONARY CHANGE")

    def reset_session(self):
        with self.lock:
            if self.recording or self.deadman or (self.stationary and self.stationary["status"] == "RUNNING") or (self.post_stop and self.post_stop["status"] == "RUNNING"):
                raise ValueError("STOP RECORDING / WAIT FOR ACTIVE MONITORS FIRST")
            for s, old in self.wheels.items():
                new = wheel(old["raw"])
                for k in ("last_at", "rpm", "pwm", "rpm_at", "pwm_at"):
                    new[k] = old[k]
                self.wheels[s] = new
            self.events.clear()
            self.post_stop = self.stationary = None
            self.post_total = {s: 0 for s in self.wheels}
            self.session_dir = None  # Never delete previously recorded files.
            self.sample_count = 0
            self.logged_raw = {s: w["raw"] for s, w in self.wheels.items()}
            self.last_run = 0.0
            self.started_at = utc_stamp()

    def start_recording(self):
        with self.lock:
            if self.recording:
                return
            if self.session_dir is not None:
                raise ValueError("CLEAR CURRENT SESSION BEFORE A NEW RECORDING")
            self.reset_session()
            self.log_root.mkdir(parents=True, exist_ok=True)
            name = datetime.now().strftime("%Y%m%d_%H%M%S")
            directory = self.log_root / name
            if directory.exists():
                directory = self.log_root / (name + "_" + datetime.now().strftime("%f"))
            directory.mkdir()
            self.session_dir = directory
            try:
                self.sample_file = (directory / "samples.csv").open("w", newline="", encoding="utf-8")
                self.event_file = (directory / "events.csv").open("w", newline="", encoding="utf-8")
                self.sample_writer = csv.DictWriter(self.sample_file, fieldnames=SAMPLE_FIELDS)
                self.event_writer = csv.DictWriter(self.event_file, fieldnames=EVENT_FIELDS)
                self.sample_writer.writeheader()
                self.event_writer.writeheader()
                self.sample_file.flush()
                self.event_file.flush()
                self.recording = True
            except Exception:
                self.close_files()
                raise

    def close_files(self):
        for file in (self.sample_file, self.event_file):
            if file:
                file.close()
        self.sample_file = self.event_file = None

    def stop_recording(self):
        with self.lock:
            self.recording = False
            self.close_files()
            if self.session_dir:
                (self.session_dir / "summary.json").write_text(json.dumps(self.snapshot()["summary"], indent=2), encoding="utf-8")

    def record_sample(self):
        with self.lock:
            if not self.recording:
                return
            row = {"timestamp": utc_stamp(), "esp32_safety": self.safety if self.fresh(self.safety_at) else None}
            for s, w in self.wheels.items():
                available = self.bridge_live()
                previous = self.logged_raw[s]
                sampled_delta = w["raw"] - previous if available and previous is not None else None
                row.update({f"encoder_{s}_raw": w["raw"] if available else None,
                            f"delta_{s}": sampled_delta,
                            f"rpm_{s}": w["rpm"] if self.fresh(w["rpm_at"]) else None,
                            f"pwm_{s}": w["pwm"] if self.fresh(w["pwm_at"]) else None})
                self.logged_raw[s] = w["raw"] if available else None
            row.update(self.observed_command)
            self.sample_writer.writerow(row)
            self.sample_file.flush()
            self.sample_count += 1

    def export_path(self, kind):
        with self.lock:
            if kind not in ("samples", "events") or not self.session_dir:
                raise ValueError("NO RECORDED SESSION")
            if self.recording:
                self.sample_file.flush()
                self.event_file.flush()
            return self.session_dir / (kind + ".csv")

    def snapshot(self):
        with self.lock:
            now = self.clock()
            live = self.bridge_live()
            wheels, summary = {}, {}
            for s, w in self.wheels.items():
                data = {k: w[k] for k in ("raw", "delta", "ticks_s", "rpm", "pwm", "min", "max", "span", "changes", "max_positive", "max_negative", "discontinuities", "reversals", "direction", "health")}
                data["health"] = w["health"] if w["warning_at"] is not None and now - w["warning_at"] < 2 else "NORMAL"
                data["available"] = live
                if not live:
                    for k in ("raw", "delta", "ticks_s", "rpm", "pwm"):
                        data[k] = None
                else:
                    if not self.fresh(w["rpm_at"]):
                        data["rpm"] = None
                    if not self.fresh(w["pwm_at"]):
                        data["pwm"] = None
                wheels[s] = data
                summary[s] = dict(total_delta=w["raw"] - w["start"] if w["raw"] is not None and w["start"] is not None else None,
                                  min=w["min"], max=w["max"], span=w["span"],
                                  max_step=max(w["max_positive"], abs(w["max_negative"])),
                                  discontinuities=w["discontinuities"], post_stop_ticks=self.post_total[s],
                                  avg_rpm=w["rpm_sum"] / w["rpm_n"] if w["rpm_n"] else None)
            right_avg = summary["right"]["avg_rpm"]
            summary["speed_ratio"] = summary["left"]["avg_rpm"] / right_avg if right_avg and summary["left"]["avg_rpm"] is not None else None
            summary["since"] = self.started_at
            # copy nested monitors so websocket serialization cannot race callbacks.
            post = json.loads(json.dumps(self.post_stop)) if self.post_stop else None
            stationary = json.loads(json.dumps(self.stationary)) if self.stationary else None
            for monitor in (post, stationary):
                if monitor:
                    monitor["remaining"] = max(0, monitor["until"] - now) if monitor["status"] == "RUNNING" else 0
            return dict(type="telemetry", timestamp=utc_stamp(), wheels=wheels,
                        ros=dict(self.ros), safety=dict(bench=self.bench, confirmed=self.confirmed,
                        deadman=self.deadman, waiting_zero_ack=self.pending_command is not None,
                        esp32_stop=self.safety if self.fresh(self.safety_at) else None,
                        gate=self.gate_reason(), reason=self.last_reason, owner=self.owner),
                        command=dict(self.command), observed_command=dict(self.observed_command),
                        run_time=now - self.run_started if self.run_started is not None else self.last_run,
                        post_stop=post, stationary=stationary, summary=summary,
                        mapping_pwm=self.mapping_pwm, odom=self.odom, events=list(self.events)[-150:],
                        recording=self.recording, session=str(self.session_dir) if self.session_dir else None,
                        sample_count=self.sample_count, publish_count=self.publish_count, nonzero_count=self.nonzero_count)
