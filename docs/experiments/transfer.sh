set -eo pipefail
source tools/go2-env.bash
export ROS_DOMAIN_ID=184 GAZEBO_MASTER_URI=http://127.0.0.1:11484
run=docs/experiments/$1
test ! -e "$run.log"
tray=false
case "$2" in
    green) obj=target_green_cyl; yaw=1.26; fixture=$2 ;;
    blue) obj=target_blue_cube; yaw=0.73; fixture=$2 ;;
    red) obj=target_red_ball; yaw=0.25; fixture=none; tray=true ;;
esac
setsid ros2 launch me332_go2 course.launch.py gui:="${GUI:-false}" arm:=true heading:=$yaw fixture:=$fixture tray:=$tray >"$run.launch.log" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" 2>/dev/null || true; sleep 4; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 40 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field header
sleep 2
{
gz model -m go2 -p
ros2 run me332_go2 transfer.py --ros-args -p use_sim_time:=true -p target:=$2 &
task=$!
while kill -0 "$task" 2>/dev/null; do
    timeout 5 gz model -m "$obj" -p
    sleep .45
done
wait "$task"
gz model -m go2 -p
for t in 1 2 3; do sleep 2; gz model -m "$obj" -p; done
} 2>&1 | tee "$run.log" | grep -E 'actual base|Error|^0\.' | cut -c1-95 | tail -13
