set -e
source docs/experiments/classic-env.sh
set -x
setsid ros2 launch robot_nav nav.launch.py gui:=false >log/wheel-nav-launch.log 2>&1 &
nav=$!
trap 'kill -INT -- -"$nav" 2>/dev/null || true; sleep 4; kill -TERM -- -"$nav" 2>/dev/null || true' EXIT
timeout 45 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose.position
for i in {1..30}; do ros2 lifecycle get /amcl | grep -q '^active' && break; sleep 1; done
ros2 topic pub --once /initialpose geometry_msgs/msg/PoseWithCovarianceStamped '{header: {frame_id: map}, pose: {pose: {orientation: {w: 1.0}}}}'
for i in {1..30}; do ros2 lifecycle get /bt_navigator | grep -q '^active' && break; sleep 1; done
ros2 action list -t
gz model -m my_robot -p
timeout 100 ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose '{pose: {header: {frame_id: map}, pose: {position: {x: 2.8, y: -2.1}, orientation: {w: 1.0}}}}' >log/nav-action.txt &
goal=$!
while kill -0 "$goal" 2>/dev/null; do gz model -m my_robot -p; sleep 1; done
wait "$goal"
cat log/nav-action.txt
gz model -m my_robot -p
timeout 8 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose.position
