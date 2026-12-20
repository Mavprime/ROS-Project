set -eo pipefail
source tools/go2-env.bash
simlog=$(mktemp docs/experiments/interaction.XXXXXX)
setsid ros2 launch me332_go2 course.launch.py  >"$simlog" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" || true; sleep 5; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 50 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field header
sleep 3
pose() {
  sleep 2
  gz model -m go2 -p

}
pose
python3 tools/interact.py --video build/interaction/wave.mp4
pose
python3 tools/interact.py --video build/interaction/wave2.mp4
pose
