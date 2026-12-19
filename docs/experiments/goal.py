"""Send a map goal, collecting ground truth independently from navigation."""
import math
import sys
import time

import rclpy
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from rclpy.qos import qos_profile_sensor_data
from action_msgs.msg import GoalStatus

rclpy.init()
node = rclpy.create_node('course_goal')
client = ActionClient(node, NavigateToPose, 'navigate_to_pose')
def record(msg):
    p = msg.pose.pose
    t = msg.header.stamp
    print('truth', t.sec + 1e-9*t.nanosec, p.position.x, p.position.y, p.position.z,
          p.orientation.x, p.orientation.y, p.orientation.z, p.orientation.w)

node.create_subscription(Odometry, 'odom/ground_truth', record, qos_profile_sensor_data)
assert client.wait_for_server(timeout_sec=20)
deadline = time.monotonic()+2
while time.monotonic()<deadline:
    rclpy.spin_once(node,timeout_sec=0.1)
x,y,yaw = map(float,sys.argv[1:4])
goal = NavigateToPose.Goal()
goal.pose.header.frame_id = 'map'
goal.pose.pose.position.x = x
goal.pose.pose.position.y = y
goal.pose.pose.orientation.z = math.sin(yaw/2)
goal.pose.pose.orientation.w = math.cos(yaw/2)
print('goal',x,y,yaw)
future = client.send_goal_async(goal)
rclpy.spin_until_future_complete(node,future,timeout_sec=12)
assert future.done() and future.result().accepted, 'goal was not acknowledged'
print('accepted')
result = future.result().get_result_async()
rclpy.spin_until_future_complete(node,result,timeout_sec=90)
if not result.done():
    cancel = future.result().cancel_goal_async()
    rclpy.spin_until_future_complete(node,cancel,timeout_sec=4)
    raise TimeoutError('goal result')
status = result.result().status
print('result',status,'SUCCEEDED' if status==GoalStatus.STATUS_SUCCEEDED else 'failed')
node.destroy_node()
rclpy.shutdown()
