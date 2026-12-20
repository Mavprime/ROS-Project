#!/usr/bin/env python3
"""Pick the known red sphere from the Classic course start marker."""
from math import atan2, cos, sin
from time import monotonic

import rclpy
from demo_session import require_mode
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import JointState, Imu
from std_msgs.msg import Float64MultiArray

JOINTS = ['reach_joint', 'cross_joint', 'lift_joint', 'left_jaw_joint', 'right_jaw_joint']


class PickBall(Node):
    def __init__(self):
        super().__init__('pick_ball')
        self.bring_closer = self.declare_parameter('bring_closer', False).value
        self.pose = self.feedback = self.imu = None
        self.create_subscription(Odometry, 'odom', self.receive_pose, 5)
        self.create_subscription(JointState, 'joint_states', self.receive_joints, qos_profile_sensor_data)
        self.create_subscription(Imu, 'imu/data', self.receive_imu, qos_profile_sensor_data)
        self.commands = self.create_publisher(Float64MultiArray, 'arm_controller/commands', 5)

    def receive_pose(self, msg):
        self.pose = msg.pose.pose

    def receive_imu(self, msg):
        self.imu = msg.orientation

    def receive_joints(self, msg):
        joints = dict(zip(msg.name, msg.position))
        if all(name in joints for name in JOINTS):
            self.feedback = [joints[name] for name in JOINTS]

    def move(self, label, target, duration, *, smooth=False):
        initial = self.feedback
        interval_ns = 4_000_000 if smooth else 10_000_000
        start = self.get_clock().now()
        deadline = monotonic() + 20
        while monotonic() < deadline:
            elapsed = (self.get_clock().now() - start).nanoseconds * 1e-9
            fraction = min(1.0, elapsed / duration)
            if smooth:
                # Smoothstep gives zero commanded velocity at both ends.
                fraction = fraction * fraction * (3 - 2*fraction)
            command = [a + fraction * (b-a) for a, b in zip(initial, target)]
            self.commands.publish(Float64MultiArray(data=command))
            until = self.get_clock().now().nanoseconds + interval_ns
            while self.get_clock().now().nanoseconds < until and monotonic() < deadline:
                rclpy.spin_once(self, timeout_sec=0.05)
            if elapsed > duration + 0.25:
                error = max(abs(a-b) for a,b in zip(self.feedback, target))
                self.get_logger().info(f'{label} target={target} measured={self.feedback} max_error={error:.5f}')
                if error > 0.005:
                    raise RuntimeError('Arm failed to track commanded position')
                return
        raise TimeoutError(label)

    def align(self):
        # Target centre and radius from the supplied course world, in metres.
        pos = self.pose.position
        q = self.imu
        yaw = atan2(2*(q.w*q.z + q.x*q.y), 1-2*(q.y*q.y + q.z*q.z))
        dx, dy = 0.95-pos.x, 0.30-pos.y
        forward = cos(yaw)*dx + sin(yaw)*dy
        cross = -sin(yaw)*dx + cos(yaw)*dy
        reach = forward - 0.40
        if not (0 <= reach <= 0.63 and abs(cross) < 0.12):
            raise ValueError('Ball outside arm workspace. Start at the marker with heading 0.25 rad.')
        # Compensate the IMU tilt at full extension. Standing body height on
        # the raised start disc was measured at 0.237 m.
        tilt = 2*((q.x*q.z-q.w*q.y)*forward + (q.y*q.z+q.w*q.x)*cross)
        drop = 0.045 - 0.237 - 0.04 - tilt
        if not -0.27 < drop < 0:
            raise ValueError('Unexpected body tilt')
        return reach, cross, drop

    def run(self):
        require_mode(self, 'red')
        deadline = monotonic() + 35
        while not (self.feedback and self.pose and self.imu and self.commands.get_subscription_count()):
            rclpy.spin_once(self, timeout_sec=0.1)
            if monotonic() > deadline:
                raise TimeoutError('Waiting for arm, odometry and IMU')
        if max(map(abs, self.feedback)) > 0.01:
            raise ValueError('Start with an empty retracted arm')
        self.move('settle', [0.0]*5, 1.5)
        reach, cross, _ = self.align()
        self.move('extend', [reach, cross, 0., 0., 0.], 3.2)
        reach, cross, drop = self.align()
        self.move('lower', [reach, cross, drop, 0., 0.], 2.0)
        self.move('close', [reach, cross, drop, 0.036, 0.036], 1.0)
        self.move('lift', [reach, cross, -0.06, 0.036, 0.036], 2.0)
        if self.bring_closer:
            # Keep the load clear of the chassis and release just above the floor.
            near = max(0.20, reach - 0.30)
            self.move('carry', [near, cross, -0.06, 0.036, 0.036], 3.0)
            self.move('place', [near, cross, drop - 0.005, 0.036, 0.036], 2.0)
            self.move('open', [near, cross, drop - 0.005, 0., 0.], 0.9)
            # Leave the open jaws beside the ball while lateral spin settles.
            self.move('settle ball', [near, cross, drop - 0.005, 0., 0.], 2.5)
            self.move('clear', [near, cross, 0., 0., 0.], 2.5)
            self.move('retract', [0.0]*5, 2.3)


if __name__ == '__main__':
    rclpy.init()
    node = PickBall()
    try:
        node.run()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
