#!/bin/bash
set -eo pipefail
source tools/go2-env.bash
run=docs/experiments/$1
test ! -e "$run.log"
setsid ros2 launch me332_go2 course.launch.py scara:=true seven:="${SEVEN:-false}" gui:=true >"$run.launch.log" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" 2>/dev/null || true; sleep 5; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 35 ros2 topic echo /me332/ready std_msgs/msg/String --once
{
timeout 5 gz model -m go2 -p || echo "Initial pose unavailable while paused"
if [[ "$2" == 'voice' ]]; then
    (
        for clip in pick16 scara-green-16 scara-blue-16; do
            python3 tools/interact.py --scara --wav "build/interaction/$clip.wav"
        done
    ) &
else
    ros2 run me332_go2 scara.py --ros-args -p use_sim_time:=true -p target:="$2" &
fi
task=$!
while kill -0 "$task" 2>/dev/null; do
    for obj in target_red_ball target_green_cyl target_blue_cube; do
        echo "$obj $(timeout 12 gz model -m "$obj" -p)"
    done
    sleep .3
done
wait "$task"
timeout 12 gz model -m go2 -p
} 2>&1 | tee "$run.log" | tail -7
