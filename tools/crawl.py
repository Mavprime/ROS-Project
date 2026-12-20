#!/usr/bin/env python3
"""One-foot-at-a-time stair gait for the ME332 Classic course."""
import math
import time

import numpy as np
import rclpy
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import JointState
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

LEGS = ('lf', 'rf', 'lh', 'rh')
NAMES = [leg+'_'+j+'_joint' for leg in LEGS for j in ('hip','upper_leg','lower_leg')]


def ik(i, xyz):
    x, y, z = xyz
    side = 1 if i % 2 == 0 else -1
    x -= .1934 if i < 2 else -.1934
    y -= side * .0465
    h = math.sqrt(max(.001, y*y + z*z - .0955**2))
    hip = math.atan2(y, -z) - math.atan2(side*.0955, h)
    knee = -2*math.acos(min(.9999, math.hypot(x, h)/.426))
    return [max(-1., min(1., hip)), math.atan2(-x,h)-knee/2, max(-2.72,min(-.84,knee))]


def level(x):
    return .1*sum(1 for edge in (.72,1.2,1.68) if x>edge) - .1*sum(
        1 for edge in (2.64,3.12,3.6) if x>edge)


class Crawl:
    def __init__(self):
        self.node = rclpy.create_node('crawl')
        self.pub = self.node.create_publisher(JointTrajectory,
            '/joint_group_effort_controller/joint_trajectory', 1)
        self.odom = self.joints = None
        self.node.create_subscription(Odometry, '/odom/ground_truth',
            lambda m: setattr(self,'odom',m), qos_profile_sensor_data)
        self.node.create_subscription(JointState, '/joint_states',
            lambda m: setattr(self,'joints',dict(zip(m.name,m.position))), qos_profile_sensor_data)
        deadline = time.monotonic()+10
        while not (self.odom and self.joints and self.pub.get_subscription_count()):
            rclpy.spin_once(self.node,timeout_sec=.1)
            if time.monotonic()>deadline:
                raise TimeoutError('Wait for Gazebo and controller activation')
        self.body = np.array([0.,0.,.245])
        self.feet = np.array([[.193 if i<2 else -.193,.142*(-1)**i,.02] for i in range(4)])
        self.start = self.now()
        self.report = -1
        self.lane = .55 if self.odom.pose.pose.position.y > .4 else 0.
        self.feet[:,1] += self.lane
        self.body[1] = self.lane

    def now(self):
        return self.node.get_clock().now().nanoseconds*1e-9

    def send(self, positions):
        msg = JointTrajectory()
        msg.joint_names = NAMES
        point = JointTrajectoryPoint()
        point.positions = [float(x) for x in positions]
        point.time_from_start.nanosec = 8000000
        msg.points = [point]
        self.pub.publish(msg)

    def segment(self, duration, body=None, foot=None, to=None, init=None):
        t0 = self.now()
        start = self.body.copy()
        end = start if body is None else np.array(body)
        if foot is not None:
            old = self.feet[foot].copy()
        deadline = time.monotonic()+duration*5+4
        while True:
            now = self.now()
            u = min(1., (now-t0)/duration)
            a = u*u*(3-2*u)
            self.body = start*(1-a)+end*a
            if foot is not None:
                self.feet[foot] = old*(1-a)+to*a
            q = np.array([ik(i,f-self.body) for i,f in enumerate(self.feet)]).flatten()
            self.send(q if init is None else init*(1-a)+q*a)
            pose = self.odom.pose.pose
            p, r = pose.position, pose.orientation
            if now-self.report>.38:
                self.report = now
                print(f'{now-self.start:5.2f} goal={self.body[0]:.3f} xyz={p.x:.3f},{p.y:.3f},{p.z:.3f} '
                      f'q={r.x:.3f},{r.y:.3f},{r.z:.3f} swing={foot}',flush=True)
            if math.hypot(r.x,r.y)>.34 or abs(p.y-self.lane)>.38 or abs(r.z)>.38:
                raise RuntimeError('Balance or progress limit')
            if u>=1:
                return
            while self.now()<now+.009:
                rclpy.spin_once(self.node,timeout_sec=.015)
                if time.monotonic()>deadline:
                    raise TimeoutError('Simulation stalled')

    def run(self):
        self.body[2] = .32
        self.segment(.9,init=np.array([self.joints[j] for j in NAMES]))
        self.segment(.3)
        for k in range(1,27):
            for pair in ([(3,), (2,0), (1,)] if k in (7,10,13) else [(3,1),(2,0)]):
                side = -(-1)**pair[0]
                for n,i in enumerate(pair):
                    x = .16*k + (.16 if i<2 else -.32)
                    dest = np.array([x, self.lane+.145*(-1)**i, level(x)+.02])
                    # Estimate the local foot frame at rest before the next load transfer.
                    self.segment(.12)
                    pose = self.odom.pose.pose
                    yaw = 2*math.atan2(pose.orientation.z,pose.orientation.w)
                    c,s = math.cos(yaw),math.sin(yaw)
                    xy = np.array([pose.position.x, pose.position.y])
                    self.feet[:,:2] = (self.feet[:,:2]-self.body[:2]) @ np.array([[c,s],[-s,c]]) + xy
                    self.body[:2] = xy
                    old = self.feet[i].copy()
                    centre = np.mean(self.feet,axis=0)
                    centre[0] += .026 if i>=2 else -.026
                    if k in (7,10,13) and i==2:
                        centre[0] += .045
                    centre[1] += side*.064
                    centre[2] = .285 + .5*(min(self.feet[:,2])+max(self.feet[:,2]))
                    self.segment(.62 if n==0 else .28, body=centre)
                    top = max(old[2],dest[2])+(.080 if abs(old[2]-dest[2])>.05 else .046)
                    self.segment(.24 if top-old[2]<.08 else .46,foot=i,to=np.array([*old[:2],top]))
                    self.segment(.30,foot=i,to=np.array([*dest[:2],top]))
                    self.segment(.24 if top-dest[2]<.08 else .46,foot=i,to=dest)
                    self.segment(.06)
        self.segment(.6,body=[4.08,self.lane,.32])
        self.segment(2.)
        if self.lane:
            self.segment(1.,body=[4.08,self.lane,.25])
            self.segment(.6)
        if self.odom.pose.pose.position.x < 3.9:
            raise RuntimeError('Rear feet have not cleared the last edge')
        print('Final pose', self.odom.pose.pose, flush=True)


if __name__ == '__main__':
    rclpy.init()
    try:
        Crawl().run()
    finally:
        rclpy.try_shutdown()
