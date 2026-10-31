#!/usr/bin/env python3
"""Independent SSD1306 status display; failure never affects the AGV stack."""
import argparse
import collections
import os
from pathlib import Path
import socket
import time

from PIL import Image, ImageDraw, ImageFont
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Imu, LaserScan
from nav_msgs.msg import Odometry
from std_msgs.msg import Bool
import smbus

from battery_provider import BatteryState, load_battery_provider


class Ssd1306:
    def __init__(self, bus, address):
        self.bus = smbus.SMBus(bus)
        self.address = address
        for command in (0xAE, 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x40,
                        0x8D, 0x14, 0x20, 0x00, 0xA1, 0xC8, 0xDA, 0x12,
                        0x81, 0x7F, 0xD9, 0xF1, 0xDB, 0x40, 0xA4, 0xA6, 0xAF):
            self.bus.write_byte_data(self.address, 0x00, command)

    def show(self, image):
        image = image.convert('1')
        data = []
        pixels = image.load()
        for page in range(8):
            for x in range(128):
                value = 0
                for bit in range(8):
                    if pixels[x, page * 8 + bit]:
                        value |= 1 << bit
                data.append(value)
        for command in (0x21, 0, 127, 0x22, 0, 7):
            self.bus.write_byte_data(self.address, 0x00, command)
        for offset in range(0, len(data), 32):
            self.bus.write_i2c_block_data(self.address, 0x40, data[offset:offset + 32])


class StatusNode(Node):
    def __init__(self):
        super().__init__('agv_oled_status')
        self.events = {name: collections.deque(maxlen=100) for name in ('odom', 'scan', 'imu')}
        self.safety = None
        self.create_subscription(Odometry, '/odom', lambda _: self.tick('odom'), 20)
        self.create_subscription(LaserScan, '/scan', lambda _: self.tick('scan'), 20)
        self.create_subscription(Imu, '/imu/data_raw', lambda _: self.tick('imu'), 20)
        self.create_subscription(Bool, '/esp32_safety', self.safety_cb, 10)

    def tick(self, name):
        self.events[name].append(time.monotonic())

    def safety_cb(self, message):
        self.safety = message.data

    def hz(self, name):
        now = time.monotonic()
        events = [value for value in self.events[name] if now - value <= 3.0]
        return (len(events) - 1) / (events[-1] - events[0]) if len(events) > 1 else 0.0

    def states(self):
        names = set(self.get_node_names())
        return {
            'slam': '/slam_toolbox' in names,
            'nav2': any(name in names for name in ('/bt_navigator', '/controller_server')),
            'amcl': '/amcl' in names,
        }


def cpu_percent(previous):
    fields = [int(value) for value in open('/proc/stat', encoding='ascii').readline().split()[1:]]
    idle, total = fields[3] + fields[4], sum(fields)
    if previous is None or total == previous[1]:
        return 0.0, (idle, total)
    return 100.0 * (1.0 - (idle - previous[0]) / (total - previous[1])), (idle, total)


def ram_percent():
    values = {}
    for line in open('/proc/meminfo', encoding='ascii'):
        key, value = line.split(':', 1)
        values[key] = int(value.split()[0])
    return 100.0 * (1.0 - values['MemAvailable'] / values['MemTotal'])


def temperature():
    try:
        return float(open('/sys/class/thermal/thermal_zone0/temp', encoding='ascii').read()) / 1000
    except (OSError, ValueError):
        return float('nan')


def draw_page(lines):
    image = Image.new('1', (128, 64))
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    for index, line in enumerate(lines[:6]):
        draw.text((0, index * 10), str(line)[:21], font=font, fill=1)
    return image


def battery_summary(reading):
    if reading.state is not BatteryState.AVAILABLE:
        return 'BAT: N/A'
    text = f'BAT {reading.voltage:.2f}V'
    if reading.percent is not None:
        text += f' {reading.percent:.0f}%'
    return text


def battery_page(reading):
    if reading.state is not BatteryState.AVAILABLE:
        return ['BATTERY', 'STATE UNAVAILABLE', 'BAT: N/A',
                'NO VERIFIED SENSOR']
    lines = ['BATTERY', 'STATE AVAILABLE', f'V {reading.voltage:.2f} V']
    lines.append(
        f'SOC {reading.percent:.0f}%'
        if reading.percent is not None else 'SOC N/A'
    )
    if reading.current is not None:
        current_line = f'I {reading.current:.2f} A'
        if reading.power is not None:
            current_line += f' P {reading.power:.1f}W'
        lines.append(current_line)
    lines.append(reading.detail)
    return lines


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bus', type=int, default=1)
    parser.add_argument('--address', type=lambda x: int(x, 0), default=0x3C)
    parser.add_argument('--page-seconds', type=float, default=2.5)
    default_battery_config = (
        Path(__file__).resolve().parent.parent / 'config' / 'oled_battery.yaml'
    )
    parser.add_argument(
        '--battery-config', default=str(default_battery_config)
    )
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    rclpy.init()
    node = StatusNode()
    battery = load_battery_provider(args.battery_config, node.get_logger())
    display = None
    retry_at = 0.0
    page = 0
    cpu_state = None
    reported_battery_state = None
    try:
        while rclpy.ok():
            deadline = time.monotonic() + (0.2 if args.once else args.page_seconds)
            while time.monotonic() < deadline:
                rclpy.spin_once(node, timeout_sec=0.1)
            now = time.monotonic()
            if display is None and now >= retry_at:
                try:
                    display = Ssd1306(args.bus, args.address)
                    node.get_logger().info(f'OLED ready: /dev/i2c-{args.bus} address 0x{args.address:02X}')
                except OSError as error:
                    node.get_logger().warning(f'OLED unavailable ({error}); retry in 10 s')
                    retry_at = now + 10
            cpu, cpu_state = cpu_percent(cpu_state)
            states = node.states()
            battery_reading = battery.sample()
            battery_text = battery_summary(battery_reading)
            if battery_reading.state is not reported_battery_state:
                node.get_logger().info(
                    f'Battery provider: {battery_reading.state.value}; '
                    f'{battery_reading.detail}'
                )
                reported_battery_state = battery_reading.state
            safety = '--' if node.safety is None else ('STOP' if node.safety else 'OK')
            mode = os.environ.get('AGV_MODE', 'AUTO')
            pages = [
                ['TOTE AGV', f'Pi5 {temperature():.1f} C', f'CPU {cpu:.0f}%',
                 f'RAM {ram_percent():.0f}%', battery_text, socket.gethostname()],
                ['ROS STATUS', f'ODOM {node.hz("odom"):.1f} Hz',
                 f'LIDAR {node.hz("scan"):.1f} Hz', f'IMU {node.hz("imu"):.1f} Hz',
                 f'SLAM {"ON" if states["slam"] else "OFF"}', battery_text],
                ['AGV MODE', f'NAV2 {"ON" if states["nav2"] else "OFF"}',
                 f'AMCL {"ON" if states["amcl"] else "OFF"}', f'SAFE {safety}',
                 f'MAP {mode}', battery_text],
                battery_page(battery_reading),
            ]
            if display is not None:
                try:
                    display.show(draw_page(pages[page]))
                except OSError as error:
                    node.get_logger().warning(f'OLED write failed ({error}); retry in 10 s')
                    display = None
                    retry_at = time.monotonic() + 10
            page = (page + 1) % len(pages)
            if args.once:
                break
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
