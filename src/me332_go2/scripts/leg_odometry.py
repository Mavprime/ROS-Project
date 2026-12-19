#!/usr/bin/env python3
"""Estimate Go2 planar motion from measured joints, CHAMP stance and IMU."""
import signal
from collections import deque
from math import atan2, cos, sin
from statistics import mean

import numpy as np
import rclpy
from scipy.spatial import cKDTree
from champ_msgs.msg import ContactsStamped
from geometry_msgs.msg import Quaternion, TransformStamped
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Imu, JointState, LaserScan
from tf2_ros import TransformBroadcaster


def rotate(q, x, y, z):
    # Apply the IMU quaternion to a body-frame vector.
    tx = 2 * (q.y * z - q.z * y)
    ty = 2 * (q.z * x - q.x * z)
    tz = 2 * (q.x * y - q.y * x)
    return (x + q.w * tx + q.y * tz - q.z * ty,
            y + q.w * ty + q.z * tx - q.x * tz,
            z + q.w * tz + q.x * ty - q.y * tx)


def foot(leg, angles, orientation):
    # Measurement chain from the pinned Go2 leg.xacro and const.xacro, metres.
    hip = angles[leg + '_hip_joint']
    thigh = angles[leg + '_upper_leg_joint']
    calf = thigh + angles[leg + '_lower_leg_joint']
    side = 1 if leg[0] == 'l' else -1
    front = 1 if leg[1] == 'f' else -1
    x = front * 0.1934 - 0.213 * (sin(thigh) + sin(calf))
    z = -0.213 * (cos(thigh) + cos(calf))
    y = side * 0.0955
    return rotate(orientation, x, side * 0.0465 + y * cos(hip) - z * sin(hip),
                  y * sin(hip) + z * cos(hip))


def transform(header, child, x, y, z, rotation):
    tf = TransformStamped()
    tf.header = header
    tf.child_frame_id = child
    tf.transform.translation.x = x
    tf.transform.translation.y = y
    tf.transform.translation.z = z
    tf.transform.rotation = rotation
    return tf


class LegOdometry(Node):
    def __init__(self):
        super().__init__('leg_odometry')
        self.imu = self.contacts = self.previous = None
        self.laser_height = self.declare_parameter('laser_height', 0.48).value
        self.x = self.y = self.vx = self.vy = 0.0
        self.history = deque(maxlen=40)
        self.reference = None
        self.create_subscription(LaserScan, 'scan', self.correct_scan, qos_profile_sensor_data)
        self.publisher = self.create_publisher(Odometry, 'odom', 10)
        self.broadcaster = TransformBroadcaster(self)
        self.create_subscription(Imu, 'imu/data', self.set_imu, qos_profile_sensor_data)
        self.create_subscription(ContactsStamped, 'foot_contacts', self.set_contacts, 5)
        self.create_subscription(JointState, 'joint_states', self.update, qos_profile_sensor_data)

    def set_imu(self, msg):
        self.imu = msg

    def set_contacts(self, msg):
        self.contacts = msg

    def correct_scan(self, scan):
        # Align planar wall returns to a nearby scan. IMU supplies orientation,
        # so only the two horizontal translation components need fitting.
        if not self.history:
            return
        stamp = rclpy.time.Time.from_msg(scan.header.stamp)
        t, q, x, y = min(self.history, key=lambda row: abs((row[0] - stamp).nanoseconds))
        if abs((t - stamp).nanoseconds) > 40_000_000:
            return
        ranges = np.array(scan.ranges)
        angles = scan.angle_min + np.arange(len(ranges)) * scan.angle_increment
        valid = np.isfinite(ranges) & (ranges > scan.range_min) & (ranges < scan.range_max)
        if valid.sum() < 70:
            return
        rays = ranges[valid]
        theta = angles[valid]
        px, py, _ = rotate(q, rays * np.cos(theta), rays * np.sin(theta), self.laser_height)
        points = np.column_stack((px, py))
        position = np.array([x, y])
        if self.reference is not None:
            tree, normals, origin, last = self.reference
            shift = position - origin
            if 0 < (stamp - last).nanoseconds < 2_000_000_000:
                correction = np.zeros(2)
                for _ in range(3):
                    predicted = points + shift + correction
                    distance, index = tree.query(predicted)
                    near = distance < 0.10
                    normal = normals[index[near]]
                    error = tree.data[index[near]] - predicted[near]
                    residual = np.sum(error * normal, axis=1)
                    if len(residual) < 50:
                        return
                    step, _, rank, _ = np.linalg.lstsq(normal, residual, rcond=0.05)
                    if rank < 2:
                        return
                    correction += step
                if np.linalg.norm(correction) < 0.09:
                    self.x += correction[0]
                    self.y += correction[1]
                    position += correction
                    if np.linalg.norm(position - origin) < 0.25:
                        return
        # Discard edges spanning a gap in the scan before computing normals.
        delta = points[4:] - points[:-4]
        lengths = np.linalg.norm(delta, axis=1)
        good = (lengths > 0.01) & (lengths < 0.30)
        if good.sum() > 50:
            tangent = delta[good] / lengths[good, None]
            normals = np.column_stack((-tangent[:, 1], tangent[:, 0]))
            self.reference = cKDTree(points[2:-2][good]), normals, position, stamp

    def update(self, msg):
        if self.imu is None or self.contacts is None:
            return
        stamp = rclpy.time.Time.from_msg(msg.header.stamp)
        for sensor in (self.imu, self.contacts):
            if abs((stamp - rclpy.time.Time.from_msg(sensor.header.stamp)).nanoseconds) > 100_000_000:
                return
        if self.previous:
            dt = (stamp - self.previous[0]).nanoseconds * 1e-9
            if 0 <= dt < 0.015:
                return
            if dt <= 0 or dt > 0.1:
                self.previous = None
                self.reference = None
                self.history.clear()
                self.vx = self.vy = 0.0
                if dt < 0:
                    self.x = self.y = 0.0

        q = self.imu.orientation
        yaw = atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y*q.y + q.z*q.z))
        angles = dict(zip(msg.name, msg.position))
        try:
            feet = [foot(leg, angles, q) for leg in ('lf', 'rf', 'lh', 'rh')]
        except KeyError:
            return
        stance = {i for i, down in enumerate(self.contacts.contacts) if down}
        if self.previous:
            _, old_feet, old_stance = self.previous
            fixed = stance & old_stance
            if fixed:
                # A foot planted in both samples moves opposite the body.
                dx = mean(old_feet[i][0] - feet[i][0] for i in fixed)
                dy = mean(old_feet[i][1] - feet[i][1] for i in fixed)
                self.x += dx
                self.y += dy
                self.vx = 0.8 * self.vx + 0.2 * (dx * cos(yaw) + dy * sin(yaw)) / dt
                self.vy = 0.8 * self.vy + 0.2 * (dy * cos(yaw) - dx * sin(yaw)) / dt
        self.previous = stamp, feet, stance

        self.history.append((stamp, q, self.x, self.y))
        odom = Odometry()
        odom.header.stamp = msg.header.stamp
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_footprint'
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        s, c = sin(yaw / 2), cos(yaw / 2)
        heading = Quaternion(z=s, w=c)
        odom.pose.pose.orientation = heading
        odom.twist.twist.linear.x = self.vx
        odom.twist.twist.linear.y = self.vy
        odom.twist.twist.angular.z = self.imu.angular_velocity.z
        self.publisher.publish(odom)
        planar = transform(odom.header, 'base_footprint', self.x, self.y, 0.0, heading)
        tilt = Quaternion(x=c*q.x+s*q.y, y=c*q.y-s*q.x, z=c*q.z-s*q.w, w=c*q.w+s*q.z)
        height = 0.02 - min(p[2] for p in feet)
        body = transform(msg.header, 'base_link', 0.0, 0.0, height, tilt)
        body.header.frame_id = 'base_footprint'
        self.broadcaster.sendTransform([planar, body])


if __name__ == '__main__':
    # Let Python interrupt spin before the ROS context is destroyed.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = LegOdometry()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
