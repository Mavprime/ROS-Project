#!/usr/bin/env python3
"""Known map targets, pose-corrected reach and jaw control in Gazebo Classic."""
from math import atan2, cos, hypot, sin
from time import monotonic

import rclpy
from demo_session import require_mode
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from scipy.spatial.transform import Rotation
from pick_ball import PickBall

TARGETS = {'green': (.30,.95), 'blue': (.95,.85), 'red': (.95,.30), 'mission': (.38,.55)}


class Transfer(PickBall):
    def __init__(self):
        super().__init__()
        self.target = self.declare_parameter('target','green').value
        self.x, self.y = TARGETS[self.target]
        self.base = None
        self.create_subscription(Odometry,'odom/ground_truth',self.locate,qos_profile_sensor_data)
        self.velocity = self.create_publisher(Twist,'cmd_vel',1)

    def locate(self, msg):
        self.base = msg.pose.pose

    def approach(self):
        deadline = monotonic()+70
        report = 0
        try:
            while monotonic()<deadline:
                rclpy.spin_once(self,timeout_sec=.05)
                p,q = self.base.position,self.base.orientation
                dx,dy = self.x-p.x,self.y-p.y
                distance = hypot(dx,dy)
                if monotonic()>report:
                    self.get_logger().info(f'Approach pose {p.x:.3f} {p.y:.3f} distance {distance:.3f}')
                    report = monotonic()+2
                if distance < .80:
                    return
                yaw = atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z))
                err = atan2(dy,dx)-yaw
                cmd = Twist()
                cmd.angular.z = max(-.35,min(.35,1.8*sin(err)))
                cmd.linear.x = min(.16, max(.05,distance-.68)) if abs(err)<.2 else 0.
                self.velocity.publish(cmd)
                until = monotonic()+.06
                while monotonic()<until:
                    rclpy.spin_once(self,timeout_sec=.005)
            raise TimeoutError('Target approach')
        finally:
            for _ in range(10):
                self.velocity.publish(Twist())
                rclpy.spin_once(self,timeout_sec=.01)

    def coords(self):
        p,q = self.base.position,self.base.orientation
        rot = Rotation.from_quat([q.x,q.y,q.z,q.w])
        x,y,z = rot.inv().apply([self.x-p.x,self.y-p.y,(.090 if self.target in ('green','blue') else .045)-p.z])
        self.get_logger().info(f'actual base {p.x:.4f},{p.y:.4f},{p.z:.4f} local {x:.4f},{y:.4f},{z:.4f}')
        if not (.4 <= x <= 1.03 and abs(y)<.12 and -.27<z-.04<0):
            raise ValueError('Target outside reach')
        return x-.40,y,z-.04

    def run(self):
        require_mode(self, self.target)
        deadline = monotonic()+30
        while not (self.feedback and self.base and self.commands.get_subscription_count()):
            rclpy.spin_once(self,timeout_sec=.05)
            if monotonic()>deadline:
                raise TimeoutError('Missing simulation feedback')
        if max(map(abs,self.feedback))>.01:
            raise ValueError('Retract the arm before starting')
        if self.target == 'blue':
            self.approach()
        self.move('settle',[0.]*5,1.4)
        x,y,_ = self.coords()
        self.move('reach',[x,y,0.,0.,0.],max(2.,x/.18))
        x,y,z = self.coords()
        self.move('align',[x,y,z+.045,0.,0.],1.9)
        x,y,z = self.coords()
        if self.target in ('green','blue'):
            z += .001
        self.move('lower',[x,y,z,0.,0.],.65)
        grip = {'green':.036, 'blue':.033, 'red':.036, 'mission':.036}[self.target]
        self.move('grasp',[x,y,z,grip,grip],1.1)
        self.move('lift',[x,y,-.07,grip,grip],2.)
        if self.target == 'mission':
            # Keep a short lever arm and both jaws closed throughout the crossing.
            import sys
            from pathlib import Path
            sys.path.insert(0, str(Path(sys.argv[0]).absolute().parent))
            from crawl import Crawl
            walker = Crawl()
            try:
                walker.run()
            finally:
                walker.node.destroy_node()
            self.move('stabilize',[x,y,-.07,grip,grip],1.)
            self.x, self.y = 4.75, .55
            near,y,z = self.coords()
            self.move('deliver',[near,y,-.07,grip,grip],2.5)
            # Allow vertical clearance for load-induced chassis pitch at extension.
            z += .018
        else:
            near = max(.08,x-.30)
            self.move('carry',[near,y,-.07,grip,grip],2.5)
        if self.target in ('green','blue'):
            z -= .011
        self.move('release height',[near,y,z+.003,grip,grip],2.)
        self.move('release',[near,y,z+.003,0.,0.],1.)
        self.move('clear',[near,y,0.,0.,0.],2.2)
        self.move('home',[0.]*5,2.)


if __name__ == '__main__':
    rclpy.init()
    node = Transfer()
    try:
        node.run()
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
