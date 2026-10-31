#!/usr/bin/env python3
"""Save one transient-local OccupancyGrid as a standard ROS YAML/PGM map."""

import argparse
import math
from pathlib import Path
import sys
import time

import rclpy
from nav_msgs.msg import OccupancyGrid
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy


def yaw_from_quaternion(q):
    return math.atan2(
        2.0 * (q.w * q.z + q.x * q.y),
        1.0 - 2.0 * (q.y * q.y + q.z * q.z),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('-f', '--file', required=True, help='output path stem')
    parser.add_argument('--timeout', type=float, default=10.0)
    args = parser.parse_args()

    output = Path(args.file).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    rclpy.init()
    node = rclpy.create_node('occupancy_grid_file_saver')
    messages = []
    qos = QoSProfile(
        reliability=ReliabilityPolicy.RELIABLE,
        durability=DurabilityPolicy.TRANSIENT_LOCAL,
        history=HistoryPolicy.KEEP_LAST,
        depth=1,
    )
    node.create_subscription(OccupancyGrid, '/map', messages.append, qos)
    deadline = time.monotonic() + args.timeout
    while not messages and time.monotonic() < deadline:
        rclpy.spin_once(node, timeout_sec=0.2)
    node.destroy_node()
    rclpy.shutdown()
    if not messages:
        print('ERROR: no /map message received', file=sys.stderr)
        return 2

    grid = messages[-1]
    width = grid.info.width
    height = grid.info.height
    if width <= 0 or height <= 0 or len(grid.data) != width * height:
        print('ERROR: invalid occupancy-grid dimensions', file=sys.stderr)
        return 3

    pixels = bytearray()
    occupied = free = unknown = 0
    for y in range(height - 1, -1, -1):
        row = grid.data[y * width:(y + 1) * width]
        for value in row:
            if value < 0:
                pixels.append(205)
                unknown += 1
            elif value >= 65:
                pixels.append(0)
                occupied += 1
            elif value <= 25:
                pixels.append(254)
                free += 1
            else:
                pixels.append(205)
                unknown += 1

    pgm_path = output.with_suffix('.pgm')
    yaml_path = output.with_suffix('.yaml')
    pgm_path.write_bytes(
        f'P5\n# ROS occupancy map\n{width} {height}\n255\n'.encode('ascii')
        + pixels
    )
    origin = grid.info.origin.position
    yaw = yaw_from_quaternion(grid.info.origin.orientation)
    yaml_path.write_text(
        f'image: {pgm_path.name}\n'
        f'mode: trinary\n'
        f'resolution: {grid.info.resolution:.9g}\n'
        f'origin: [{origin.x:.9g}, {origin.y:.9g}, {yaw:.9g}]\n'
        'negate: 0\n'
        'occupied_thresh: 0.65\n'
        'free_thresh: 0.25\n',
        encoding='ascii',
    )
    print(
        f'SAVED yaml={yaml_path} pgm={pgm_path} width={width} height={height} '
        f'resolution={grid.info.resolution:.6f} occupied={occupied} '
        f'free={free} unknown={unknown}'
    )
    return 0


if __name__ == '__main__':
    sys.exit(main())
