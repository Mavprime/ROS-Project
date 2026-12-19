set -e
source tools/go2-env.bash
for arm in false true; do
    log="docs/experiments/shutdown-$arm.log"
    setsid ros2 launch me332_go2 course.launch.py arm:="$arm" >"$log" 2>&1 &
    sim=$!
    trap 'kill -INT -- -"$sim" 2>/dev/null || true' EXIT
    timeout 35 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field header
    sleep 2
    kill -INT -- -"$sim"
    wait "$sim" || true
    trap - EXIT
    grep 'leg_odometry.py.*finished cleanly' "$log"
done
