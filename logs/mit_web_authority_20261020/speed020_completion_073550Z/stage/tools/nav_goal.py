#!/usr/bin/env python3
"""Explicit TOTE AGV NavigateToPose CLI. Never sends a default goal."""

from __future__ import annotations

import argparse
import math
import sys
import time

import rclpy
from action_msgs.srv import CancelGoal
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.node import Node


class GoalClient(Node):
    def __init__(self):
        super().__init__("agv_nav_goal_cli")
        self.client = ActionClient(self, NavigateToPose, "/navigate_to_pose")
        self.cancel_client = self.create_client(CancelGoal, "/navigate_to_pose/_action/cancel_goal")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--status", action="store_true", help="read-only action-server availability")
    mode.add_argument("--cancel", action="store_true", help="cancel active navigation goals")
    mode.add_argument("--send", action="store_true", help="send the explicitly supplied coordinate goal")
    parser.add_argument("--x", type=float)
    parser.add_argument("--y", type=float)
    parser.add_argument("--yaw-deg", type=float)
    args = parser.parse_args()
    rclpy.init()
    node = GoalClient()
    try:
        available = node.client.wait_for_server(timeout_sec=1.0)
        if args.status:
            print(f"NavigateToPose action server: {'READY' if available else 'NOT_READY'}")
            return 0 if available else 1
        if args.cancel:
            if not node.cancel_client.wait_for_service(timeout_sec=1.0):
                print("[ERROR] cancel service is not ready", file=sys.stderr)
                return 1
            future = node.cancel_client.call_async(CancelGoal.Request())
            rclpy.spin_until_future_complete(node, future, timeout_sec=3.0)
            print("Cancel request sent" if future.done() else "Cancel request timed out")
            return 0 if future.done() else 1
        values = (args.x, args.y, args.yaw_deg)
        if any(value is None or not math.isfinite(value) for value in values):
            parser.error("--send requires finite --x, --y, and --yaw-deg")
        if not available:
            print("[ERROR] NavigateToPose action server is not ready", file=sys.stderr)
            return 1
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "map"
        goal.pose.header.stamp = node.get_clock().now().to_msg()
        goal.pose.pose.position.x = args.x
        goal.pose.pose.position.y = args.y
        half = math.radians(args.yaw_deg) / 2.0
        goal.pose.pose.orientation.z = math.sin(half)
        goal.pose.pose.orientation.w = math.cos(half)
        future = node.client.send_goal_async(goal)
        rclpy.spin_until_future_complete(node, future, timeout_sec=5.0)
        handle = future.result() if future.done() else None
        if handle is None or not handle.accepted:
            print("[ERROR] goal rejected or timed out", file=sys.stderr)
            return 1
        print("Goal accepted; monitoring feedback/results is available through Nav2/RViz/mobile API")
        result = handle.get_result_async()
        while rclpy.ok():
            rclpy.spin_until_future_complete(node, result, timeout_sec=0.25)
            if result.done():
                print(f"NavigateToPose result status={result.result().status}")
                return 0
            time.sleep(0.05)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
