set -eo pipefail
source tools/go2-env.bash
run=docs/experiments/$1
test ! -e "$run.log"
shift
setsid ros2 launch me332_go2 course.launch.py gui:="${GUI:-false}" "$@" >"$run.launch.log" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" 2>/dev/null || true; sleep 4; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 40 ros2 topic echo /odom/ground_truth nav_msgs/msg/Odometry --once --field header
sleep 2
{
gz model -m go2 -p
python3 tools/crawl.py --ros-args -p use_sim_time:=true
sleep 1
gz model -m go2 -p
} 2>&1 | tee "$run.log" | tail -10
