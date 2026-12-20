set -eo pipefail
source tools/go2-env.bash
simlog=$(mktemp docs/experiments/stairs.XXXXXX)
setsid ros2 launch me332_go2 course.launch.py stairs:=true heading:=0.0 >"$simlog" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" || true; sleep 5; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 50 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field header
sleep 3

echo "$simlog"
gz model -m go2 -p
python3 tools/stairs.py --ros-args -p use_sim_time:=true
sleep 2
gz model -m go2 -p
