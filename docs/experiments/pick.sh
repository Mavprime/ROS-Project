set -eo pipefail
source tools/go2-env.bash
run=docs/experiments/$1
setsid ros2 launch me332_go2 course.launch.py arm:=true heading:=0.25 >"$run.launch.log" 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" 2>/dev/null || true; sleep 4; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
timeout 40 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose.position
sleep 2
ros2 control list_controllers
gz model -m go2 -p
gz model -m target_red_ball -p
ros2 run me332_go2 pick_ball.py --ros-args -p use_sim_time:=true &
pick=$!
while kill -0 "$pick" 2>/dev/null; do
    gz model -m target_red_ball -p
    sleep 0.25
done
wait "$pick"
gz model -m go2 -p
gz model -m target_red_ball -p
sleep 3
gz model -m target_red_ball -p
timeout 4 ros2 run tf2_ros tf2_echo base_link lift >"$run.tf.log" || test "$?" -eq 124
