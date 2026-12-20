set -eo pipefail
source tools/go2-env.bash
export ROS_DOMAIN_ID=72 GAZEBO_MASTER_URI=http://127.0.0.1:11372
run=docs/experiments/$1
test ! -e "$run.log"
setsid ros2 launch me332_go2 course.launch.py navigation:=true arm:=true gui:=true >"$run.launch.log" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" 2>/dev/null || true; if [ -n "$rec" ]; then kill -INT -- -"$rec" 2>/dev/null || true; fi; sleep 6; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 45 ros2 topic echo /me332/ready std_msgs/msg/String --once
timeout 26 ros2 topic echo /map nav_msgs/msg/OccupancyGrid --field info --once
setsid ros2 topic echo /odom/ground_truth nav_msgs/msg/Odometry --field pose.pose --csv >"$run.csv" &
rec=$!
for i in {1..10}; do
 if ros2 lifecycle get /bt_navigator |grep -q '^active'; then break; fi
 sleep 1
done
{
python3 tools/interact.py --wav build/interaction/maze16.wav
sleep 1
gz model -m go2 -p
} 2>&1 | tee "$run.log"
