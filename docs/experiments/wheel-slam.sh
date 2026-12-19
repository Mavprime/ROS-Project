set -e
source docs/experiments/classic-env.sh
set -x
setsid ros2 launch robot_nav gazebo.launch.py gui:=false verbose:=true >log/wheel-sim.log 2>&1 &
sim=$!
setsid ros2 launch robot_nav slam.launch.py >log/wheel-slam.log 2>&1 &
slam=$!
trap 'kill -INT -- -"$sim" -"$slam" 2>/dev/null || true; sleep 3; kill -TERM -- -"$sim" -"$slam" 2>/dev/null || true' EXIT
timeout 55 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose.position
gz model -m my_robot -p
timeout 6 ros2 topic echo /scan --once --field angle_increment
ros2 topic list -t
timeout 10 ros2 topic echo /map --once --field info
ros2 topic pub -r 10 -t 30 /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.15}}' | tail -2
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist '{}'
gz model -m my_robot -p
timeout 10 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose.position
timeout 8 ros2 run tf2_ros tf2_echo map base_footprint | head -28 || true
timeout 10 ros2 run nav2_map_server map_saver_cli -f log/wheel-test-map
python3 - <<'PY'
from PIL import Image
from collections import Counter
m=Image.open('log/wheel-test-map.pgm')
print(m.size, Counter(m.getdata()))
PY
