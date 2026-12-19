set -eo pipefail
source tools/go2-env.bash
run=docs/experiments/$1
setsid ros2 launch me332_go2 course.launch.py arm:="${ME332_ARM:-false}" >"$run.course.log" 2>&1 &
sim=$!
cleanup() {
    for pid in ${nav:-} "$sim"; do kill -INT -- -"$pid" 2>/dev/null || true; done
    sleep 4
    for pid in ${nav:-} "$sim"; do kill -TERM -- -"$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
set -x
timeout 35 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose.position
sleep 2
setsid ros2 launch me332_go2 navigation.launch.py >"$run.nav.log" 2>&1 &
nav=$!
timeout 25 ros2 topic echo /map nav_msgs/msg/OccupancyGrid --once --field info
for i in {1..20}; do
    if ros2 lifecycle get /bt_navigator | grep -q '^active'; then break; fi
    sleep 1
done
timeout 4 ros2 run tf2_ros tf2_echo map base_footprint | head -14 || true
gz model -m go2 -p
ros2 action list -t
python3 -u docs/experiments/goal.py "${2:-0}" "${3:--2.1}" "${4:--1.57079633}" >"$run.action.log" 2>&1 || true
tail -5 "$run.action.log"
if [[ "$1" == corner-* ]] && grep -q SUCCEEDED "$run.action.log"; then
    sleep 2
    python3 -u docs/experiments/goal.py -1.25 -3.6 -3.14159 >"$run.turn.log" 2>&1 || true
    tail -5 "$run.turn.log"
fi
sleep 2
gz model -m go2 -p
timeout 6 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose
timeout 4 ros2 run tf2_ros tf2_echo map base_footprint | head -14 || true
timeout 12 ros2 run nav2_map_server map_saver_cli -f "$run-map"
grep -q SUCCEEDED "$run.action.log"
if [[ "$1" == corner-* ]]; then grep -q SUCCEEDED "$run.turn.log"; fi
