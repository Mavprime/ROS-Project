set -eo pipefail
source tools/go2-env.bash
run=docs/experiments/$1
setsid ros2 launch me332_go2 course.launch.py arm:=true >"$run.course.log" 2>&1 &
sim=$!
cleanup() {
    for pid in ${nav:-} ${record:-} "$sim"; do kill -INT -- -"$pid" 2>/dev/null || true; done
    sleep 4
    for pid in ${nav:-} ${record:-} "$sim"; do kill -TERM -- -"$pid" 2>/dev/null || true; done
}
trap cleanup EXIT
timeout 40 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field header
setsid ros2 topic echo /odom/ground_truth --csv --field pose.pose >"$run.csv" &
record=$!
sleep 2
setsid ros2 launch me332_go2 navigation.launch.py >"$run.nav.log" 2>&1 &
nav=$!
timeout 30 ros2 topic echo /map nav_msgs/msg/OccupancyGrid --once --field info
for i in {1..15}; do
    if ros2 lifecycle get /bt_navigator | grep -q '^active'; then break; fi
    sleep 1
done
status=0
ros2 run me332_go2 maze.py || status=$?
sleep 2
gz model -m go2 -p
timeout 6 ros2 topic echo /odom --once --field pose.pose.position
timeout 12 ros2 run nav2_map_server map_saver_cli -f "$run-map"
exit "$status"
