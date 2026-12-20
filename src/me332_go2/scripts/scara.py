#!/usr/bin/env python3
"""Four- and seven-axis SCARA, positive elbow branch. Lengths in metres."""
from math import acos, atan2, hypot
from time import monotonic

import rclpy
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from scipy.spatial.transform import Rotation

from demo_session import cross_stairs, require_mode
from pick_ball import PickBall

AXES = ['shoulder', 'elbow', 'quill', 'wrist', 'left_jaw', 'right_jaw']
SEVEN_AXES = ['shoulder', 'elbow', 'extension', 'quill', 'wrist', 'pitch', 'roll',
              'left_jaw', 'right_jaw']
EXTENSION = {'red': .055, 'green': .085, 'blue': .14}
# Object centre in the world, grasp reference height, receiving point, jaw yaw.
TASKS = {
    'red': ((.95, .30), .073, (.655, .22), .25),
    'green': ((.30, .95), .090, (.24, .635), 0.),
    'blue': ((.95, .85), .090, (.72, .625), 0.),
}


def solve(x, y, z, yaw):
    # Both links have the same length. Joint zeros include the folded offsets.
    x -= .105
    radius = hypot(x, y)
    if not .16 < radius < 1.235:
        raise ValueError(f'Outside SCARA workspace, radius {radius:.3f} m')
    elbow = 2 * acos(radius / 1.24)
    shoulder = atan2(y, x) - elbow/2
    joints = [shoulder+1.3, elbow-2.6, z-.04, yaw-shoulder-elbow+1.3]
    for name, value, (low, high) in zip(AXES, joints,
            [(-1.35, 2.8), (-2.48, .29), (-.28, .06), (-3.1, 3.1)]):
        if not low <= value <= high:
            raise ValueError(f'{name} limit at {value:.3f}')
    return joints


def solve_seven(position, orientation, extension):
    """Solve a full tool pose relative to the trunk at a selected rail extension."""
    # Move from the grasp centre to the intersection of the three wrist axes.
    x, y, z = position + orientation.apply([0., 0., .109])
    x -= .105
    first, second = .62, .62 + extension
    cosine = (x*x + y*y - first**2 - second**2) / (2*first*second)
    if not -1. <= cosine <= 1.:
        raise ValueError('Wrist outside telescoping workspace')
    elbow = acos(cosine)
    shoulder = atan2(y, x) - atan2(second*(1-cosine**2)**.5, first+second*cosine)
    yaw, pitch, roll = orientation.as_euler('ZYX')
    # Pivot height at zero stroke is 0.114 + 0.066 - 0.184 + 0.109.
    joints = [shoulder+1.3, elbow-2.6, extension, z-.105,
              yaw-shoulder-elbow+1.3, pitch, roll]
    limits = [(-1.35, 2.8), (-2.48, .29), (0., .15), (-.24, .039),
              (-3.1, 3.1), (-.52, .52), (-.52, .52)]
    for name, value, (low, high) in zip(SEVEN_AXES, joints, limits):
        if not low <= value <= high:
            raise ValueError(f'{name} limit at {value:.3f}')
    return joints


class Scara(PickBall):
    def __init__(self):
        super().__init__()
        self.base = None
        self.seven = False
        self.extension = 0.
        self.create_subscription(Odometry, 'odom/ground_truth', self.locate, qos_profile_sensor_data)

    def locate(self, msg):
        self.base = msg.pose.pose

    def receive_joints(self, msg):
        values = dict(zip(msg.name, msg.position))
        if 'extension_joint' in values:
            self.seven = True
        axes = SEVEN_AXES if self.seven else AXES
        if all(key+'_joint' in values for key in axes):
            self.feedback = [values[key+'_joint'] for key in axes]

    def goal(self, xy, height, yaw, pitch=0., roll=0.):
        p, q = self.base.position, self.base.orientation
        rot = Rotation.from_quat([q.x, q.y, q.z, q.w])
        x, y, z = rot.inv().apply([xy[0]-p.x, xy[1]-p.y, height-p.z])
        self.get_logger().info(f'base=({p.x:.4f},{p.y:.4f},{p.z:.4f}) rpy={rot.as_euler("xyz")}')
        if self.seven:
            tool = Rotation.from_euler('ZYX', [yaw, pitch, roll])
            return solve_seven([x, y, z], rot.inv()*tool, self.extension)
        return solve(x, y, z, yaw-rot.as_euler('xyz')[2])

    def step(self, label, goal, grip, duration):
        delta = [abs(a-b) for a, b in zip(goal, self.feedback)]
        rates = [.65, .7, .10, .15, .85, .45, .45] if self.seven else [.65, .7, .15, .85]
        duration = max(duration, max(d/rate for d, rate in zip(delta, rates)))
        if self.seven:
            duration *= 1.8 if label == 'carry' else 1.25
        self.move(label, goal+[grip, grip], duration, smooth=self.seven)

    def run(self):
        target = self.declare_parameter('target', 'red').value
        mission = target == 'mission'
        order = ['red','green','blue'] if target == 'all' else ['red' if mission else target]
        if not all(name in TASKS for name in order):
            raise ValueError('Use red, green, blue, all or mission')
        require_mode(self, 'seven_mission' if mission else 'scara')
        deadline = monotonic()+12
        while not (self.feedback and self.base and self.commands.get_subscription_count()):
            rclpy.spin_once(self, timeout_sec=.1)
            if monotonic()>deadline:
                raise TimeoutError('Missing SCARA joint or base feedback')
        folded = [0.] * (7 if self.seven else 4)
        if self.seven and not mission:
            # Keep the elbow inside the near wall even after stance drift.
            # Counter-rotate the wrist so the empty jaws face forward.
            folded[0], folded[4] = .30, -.30
        home_error = max(abs(a-b) for a, b in zip(self.feedback, folded + [0., 0.]))
        if min(max(map(abs, self.feedback)), home_error) > .012:
            raise RuntimeError('Start with the arm folded and empty')
        clearance = .24 if self.seven else .26
        if mission:
            clearance = .21
        # Hold the measured home while the first simulation clock samples arrive.
        home = folded if home_error <= .012 else [0.] * len(folded)
        self.step('settle', home, 0., .8)
        for name in order:
            source, z, dest, yaw = TASKS[name]
            if mission:
                source, dest, yaw = (.38, .55), (4.75, .55), 0.
            self.get_logger().info(f'{name} from {source} to {dest}')
            # Recalculate after extension to compensate stance pitch under load.
            # Limit spread inside the ball receiver's 220 mm rim.
            opened = 0. if name == 'red' else -.018
            self.extension = 0. if mission else EXTENSION[name]
            if self.seven and name == 'blue':
                # Reposition the elbow over the same target before descending.
                self.extension = .035
                self.step('preposition', self.goal(source, clearance, yaw), opened, 2.4)
                self.extension = EXTENSION[name]
            self.step('swing', self.goal(source, clearance, yaw), opened, 2.4)
            self.step('approach', self.goal(source,z+.065,yaw), opened, 1.6)
            grasp = self.goal(source,z,yaw)
            self.step('descend', grasp, opened, 1.)
            grip = .036 if name == 'red' else .030
            if self.seven and name != 'red':
                grip = .036
            self.step('grip', grasp, grip, 1.2)
            # Clear the stand vertically before sweeping the links.
            raised = grasp.copy()
            raised[3 if self.seven else 2] += .135
            self.step('lift', raised, grip, 1.7)
            if mission:
                cross_stairs()
                # Refresh base pose and arm feedback after the gait's own spin loop.
                self.step('stabilize', raised, grip, 1.)
            elif self.seven and name == 'red':
                # Tip the loaded tool on each axis, then level it over the receiver.
                self.step('pitch', self.goal((.86, .28), .215, yaw, pitch=.23), grip, 1.35)
                self.step('roll', self.goal((.76, .25), .215, yaw, roll=-.24), grip, 1.45)
            self.step('carry', self.goal(dest, .20 if mission else .23, yaw), grip, 2.)
            # At full rail extension the chassis can pitch forward under load.
            # Keep the cube support lips clear of the floor as the jaws open.
            release_height = .105 if self.seven and name == 'blue' else .080
            place = self.goal(dest, release_height, yaw)
            self.step('lower', place, grip, 1.7)
            self.step('open', place, opened, 1.2)
            if self.seven and not mission:
                # Retract along the quill before swinging. A pitched chassis can
                # put a fixed world clearance above the 39 mm upper stroke limit.
                clear = place.copy()
                clear[3] = min(.035, place[3] + .15)
            else:
                clear = self.goal(dest, clearance, yaw)
            self.step('clear', clear, opened, 1.8)
            self.step('fold', folded, 0., 2.)


if __name__ == '__main__':
    rclpy.init()
    node = Scara()
    try:
        node.run()
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
