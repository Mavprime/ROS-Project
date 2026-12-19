set -eo pipefail
source tools/go2-env.bash
run=docs/experiments/$1
setsid ros2 launch me332_go2 course.launch.py >"$run.course.log" 2>&1 &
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
goal_pose='{pose: {header: {frame_id: map}, pose: {position: {x: 0.0, y: -2.1}, orientation: {z: -0.70710678, w: 0.70710678}}}}'
timeout 100 ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose "${2:-$goal_pose}" >"$run.action.log" 2>&1 &
goal=$!
while kill -0 "$goal" 2>/dev/null; do gz model -m go2 -p; sleep 1; done
wait "$goal" || true
cat "$run.action.log"
sleep 2
gz model -m go2 -p
timeout 6 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose
timeout 4 ros2 run tf2_ros tf2_echo map base_footprint | head -14 || true
timeout 12 ros2 run nav2_map_server map_saver_cli -f "$run-map"
grep -q SUCCEEDED "$run.action.log"
