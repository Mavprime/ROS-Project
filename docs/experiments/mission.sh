set -eo pipefail
source tools/go2-env.bash
run=docs/experiments/$1
test ! -e "$run.log"
shift
setsid ros2 launch me332_go2 course.launch.py gui:="${GUI:-false}" "$@" >"$run.launch.log" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" 2>/dev/null || true; sleep 4; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 45 ros2 topic echo /odom/ground_truth nav_msgs/msg/Odometry --once --field header
sleep 2
{
gz model -m go2 -p
args=()
if [[ " $* " == *" seven:=true "* ]]; then args+=(--scara); fi
python3 tools/interact.py "${args[@]}" --wav build/interaction/request.ezDv.wav &
task=$!
while kill -0 "$task" 2>/dev/null; do
    echo "ball $(timeout 5 gz model -m target_red_ball -p)"
    sleep 1.8
done
wait "$task"
for i in 1 2 3; do sleep 2; echo "ball $(timeout 5 gz model -m target_red_ball -p)"; done
sleep 1
gz model -m go2 -p
} 2>&1 | tee "$run.log" | tail -10
