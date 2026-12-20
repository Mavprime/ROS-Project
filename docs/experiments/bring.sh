set -eo pipefail
source tools/go2-env.bash
simlog=$(mktemp docs/experiments/interaction.XXXXXX)
setsid ros2 launch me332_go2 course.launch.py arm:=true heading:=0.25 >"$simlog" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" || true; sleep 5; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 50 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field header
sleep 3
pose() {
  sleep 2
  gz model -m go2 -p
  gz model -m target_red_ball -p
}
pose
python3 tools/interact.py --wav build/interaction/bring16.wav &
task=$!
while kill -0 "$task" 2>/dev/null; do
    gz model -m target_red_ball -p
    sleep 0.8
done
wait "$task"
pose
sleep 2
pose
