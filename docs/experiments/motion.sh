set -e
source tools/go2-env.bash
run=docs/experiments/$1
setsid ros2 launch me332_go2 course.launch.py >"$run.launch.log" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" 2>/dev/null || true; sleep 4; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 70 python3 -u docs/experiments/motion.py >"$run.log" 2>&1 &
probe=$!
sleep 9
tail -6 "$run.launch.log"
ros2 control list_controllers
gz model -m go2 -p
wait "$probe"
grep -v ^sample "$run.log"
gz model -m go2 -p
