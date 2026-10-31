"""No rclpy import, DDS endpoint, serial I/O, or physical motor in any mock test."""
import threading
import time


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class MockAdapter:
    def __init__(self, threaded=False):
        self.engine = None
        self.connected = True
        self.bridge = True
        self.conflicts = []
        self.publisher = False
        self.duplicate_node = False
        self.commands = []
        self.threaded = threaded
        self.halt = threading.Event()
        self.thread = None
        self.counts = {"left": 12000, "right": -13000}
        self.simulate_motion = False
        self.watchdog_simulation = False
        self.last_command_at = None

    def attach(self, engine):
        self.engine = engine

    def refresh(self):
        return dict(connected=self.connected, bridge=self.bridge, conflicts=list(self.conflicts),
                    publisher=self.publisher, duplicate_node=self.duplicate_node)

    def ensure_publisher(self):
        self.publisher = True

    def publish(self, linear, angular):
        assert self.publisher
        self.commands.append((linear, angular))
        self.last_command_at = time.monotonic()
        self.engine.observe_command(linear, angular)

    def feed(self):
        for side in self.counts:
            active = self.simulate_motion and self.engine.deadman and any(self.engine.command.values())
            if active:
                direction = 1 if self.engine.command["linear_x"] >= 0 else -1
                self.counts[side] += direction * (3 if side == "left" else -4)
            self.engine.value(side, "rpm", 15.0 if active else 0.0)
            self.engine.value(side, "pwm", 120 if active else 0)
            self.engine.raw(side, self.counts[side])
        stopped = self.watchdog_simulation and (self.last_command_at is None or time.monotonic() - self.last_command_at > .5)
        self.engine.safety_value(stopped)
        self.engine.refresh()

    def start(self):
        self.feed()
        if self.threaded:
            def loop():
                while not self.halt.wait(0.05):
                    self.feed()
                    self.engine.tick()
            self.thread = threading.Thread(target=loop, daemon=True)
            self.thread.start()

    def close(self):
        self.halt.set()
        if self.thread:
            self.thread.join(timeout=2)
