#!/usr/bin/env python3
"""Straight stair run from heading zero. Gazebo ground truth is logged separately."""
import math
import time

import rclpy
from geometry_msgs.msg import Twist
from sensor_msgs.msg import Imu
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data


def main():
    rclpy.init()
    node = rclpy.create_node('stair_run')
    cmd = node.create_publisher(Twist, '/cmd_vel', 1)
    pose = {}
    node.create_subscription(Imu, '/imu/data', lambda m: pose.update(imu=m.orientation),
                             qos_profile_sensor_data)
    for topic in ['/odom', '/odom/ground_truth']:
        node.create_subscription(Odometry, topic,
            lambda m, t=topic: pose.update({t: m.pose.pose}), qos_profile_sensor_data)
    start = None
    last = -1
    deadline = time.monotonic() + 50
    try:
        while time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=.04)
            if 'imu' not in pose or '/odom' not in pose or not cmd.get_subscription_count():
                continue
            now = node.get_clock().now().nanoseconds*1e-9
            if start is None:
                start = now
            elapsed = now - start
            if elapsed < last+.05:
                continue
            odom = pose['/odom']
            q = odom.orientation
            yaw = math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.z*q.z+q.y*q.y))
            if int(elapsed*2) != int(last*2) and '/odom/ground_truth' in pose:
                truth = pose['/odom/ground_truth']
                p, r = truth.position, truth.orientation
                print(f'{elapsed:.2f} odom={odom.position.x:.3f} yaw={yaw:.2f} '
                      f'xyz={p.x:.3f},{p.y:.3f},{p.z:.3f} tilt={math.hypot(r.x,r.y):.3f}', flush=True)
            last = elapsed
            if elapsed >= 30 or odom.position.x >= 4.3:
                break
            r = pose['imu']
            if math.hypot(r.x, r.y) > .54:
                print('Stopping on excessive tilt')
                break
            msg = Twist()
            msg.linear.x = 0.25
            msg.angular.z = max(-.25, min(.25, -1.6*yaw-.6*odom.position.y))
            cmd.publish(msg)
    finally:
        for _ in range(5):
            cmd.publish(Twist())
            time.sleep(.05)
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
