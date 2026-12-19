import math
import time
import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from rclpy.qos import qos_profile_sensor_data
from champ_msgs.msg import ContactsStamped
from tf2_ros import Buffer, TransformListener


rclpy.init()
node = rclpy.create_node('measure_motion')
tf = Buffer()
listener = TransformListener(tf, node)
latest = {}
def subscribe(name, cls):
    node.create_subscription(cls, name, lambda msg: latest.update({name:msg}), qos_profile_sensor_data)
for topic in ('odom', 'odom/ground_truth'):
    subscribe(topic, Odometry)
subscribe('scan', LaserScan)
subscribe('foot_contacts', ContactsStamped)
pub = node.create_publisher(Twist,'cmd_vel',10)
deadline = time.monotonic() + 60

def spin():
    rclpy.spin_once(node, timeout_sec=0.1)
    if time.monotonic() > deadline:
        raise TimeoutError(list(latest))

def coords(name):
    pose = latest[name].pose.pose
    q = pose.orientation
    return (pose.position.x, pose.position.y, pose.position.z,
            math.atan2(2*(q.w*q.z+q.x*q.y),1-2*(q.y*q.y+q.z*q.z)))

def now():
    t = latest['odom/ground_truth'].header.stamp
    return t.sec + 1e-9*t.nanosec

def report(phase):
    truth = coords('odom/ground_truth')
    odom = coords('odom')
    print(phase, round(now(),2),'xyz,yaw truth',*(round(v,4) for v in truth),
          'estimate',*(round(v,4) for v in odom),'contacts',list(latest['foot_contacts'].contacts))
    return truth,odom

while len(latest)<4 or not pub.get_subscription_count():
    spin()
scan = latest['scan']
print('scan',scan.header.frame_id,len(scan.ranges),sum(map(math.isfinite,scan.ranges)))
try:
    for phase,duration,v,w in [('settle',2,0,0),('stand',1.5,0,0),('walk',4,0.18,0),('stop',2,0,0),('turn',3,0,0.35),('halt',2,0,0),('hold',2,0,0)]:
        start = now()
        next_sample = start
        cmd = Twist()
        cmd.linear.x = float(v)
        cmd.angular.z = float(w)
        while now()-start < duration:
            spin()
            if now()>=next_sample:
                pub.publish(cmd)
                if phase in ('walk','turn'):
                    report('sample')
                next_sample = now()+0.09
        report(phase)
    for frame in ['base_footprint','base_link','laser_link']:
        print(frame,tf.lookup_transform('odom',frame,rclpy.time.Time()).transform)
finally:
    pub.publish(Twist())
    node.destroy_node()
    rclpy.shutdown()
