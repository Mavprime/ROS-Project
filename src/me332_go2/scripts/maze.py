#!/usr/bin/env python3
"""Follow the five traversable corridors in the official ME332 maze."""
from math import cos, pi, sin
import time

from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
import rclpy
from rclpy.action import ActionClient

ROUTE = [(0., -3.6, -pi/2), (-3.6, -3.6, -pi), (-3.6, -2.4, pi/2),
         (-6., -2.4, pi), (-6., -6., -pi/2)]


def navigate(node, client, x, y, yaw):
    goal = NavigateToPose.Goal()
    goal.pose.header.frame_id = 'map'
    pose = goal.pose.pose
    pose.position.x, pose.position.y = x, y
    pose.orientation.z, pose.orientation.w = sin(yaw/2), cos(yaw/2)
    node.get_logger().info(f'Sending goal {x}, {y}')
    request = client.send_goal_async(goal)
    rclpy.spin_until_future_complete(node, request, timeout_sec=15)
    if not request.done() or not request.result().accepted:
        raise RuntimeError('Nav2 did not acknowledge goal')
    handle = request.result()
    future = handle.get_result_async()
    rclpy.spin_until_future_complete(node, future, timeout_sec=150)
    if not future.done():
        rclpy.spin_until_future_complete(node, handle.cancel_goal_async(), timeout_sec=5)
        raise TimeoutError('Navigation timed out')
    if future.result().status != GoalStatus.STATUS_SUCCEEDED:
        raise RuntimeError(f'Goal failed with status {future.result().status}')
    node.get_logger().info(f'SUCCEEDED {x}, {y}')


if __name__ == '__main__':
    rclpy.init()
    node = rclpy.create_node('maze_mission')
    client = ActionClient(node, NavigateToPose, 'navigate_to_pose')
    try:
        if not client.wait_for_server(timeout_sec=45):
            raise RuntimeError('Start navigation.launch.py first')
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
        for point in ROUTE:
            navigate(node, client, *point)
            time.sleep(1)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
