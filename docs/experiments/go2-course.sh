set -e
source docs/experiments/classic-env.sh
source "$(cat log/go2-prefix)/install/setup.bash"
set -x
world="$PWD/src/robot_nav/worlds/me332_final_project_classic.world"
setsid ros2 launch go2_config gazebo.launch.py world:="$world" robot_name:=go2 world_init_heading:=-1.5708 world_init_z:=0.255 gui:=false rviz:=false headless:=True >log/go2-course-launch.log 2>&1 &
sim=$!
trap 'kill -INT -- -"$sim" 2>/dev/null || true; sleep 4; kill -TERM -- -"$sim" 2>/dev/null || true' EXIT
for i in {1..35}; do grep -q 'Successfully spawned entity' log/go2-course-launch.log && break; kill -0 "$sim" || { tail -30 log/go2-course-launch.log; exit 1; }; sleep 1; done
grep 'Successfully spawned entity' log/go2-course-launch.log
ros2 service call /get_model_list gazebo_msgs/srv/GetModelList "{}"
for i in {1..20}; do timeout 4 ros2 control list_controllers >log/go2-controllers.txt && grep -E 'joint_group_effort_controller.*active' log/go2-controllers.txt && break; sleep 1; done
cat log/go2-controllers.txt
grep -E 'joint_group_effort_controller.*active' log/go2-controllers.txt
ros2 topic list -t
timeout 6 ros2 topic echo /joint_states sensor_msgs/msg/JointState --once --field position
sleep 2
gz model -m go2 -p
ros2 topic pub -r 15 -t 60 /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.18}}' | tail -2
ros2 topic pub -r 10 -t 5 /cmd_vel geometry_msgs/msg/Twist '{}' | tail -2
gz model -m go2 -p
sleep 2
gz model -m go2 -p
timeout 6 ros2 topic echo /odom/ground_truth nav_msgs/msg/Odometry --once --field pose.pose
timeout 5 ros2 run tf2_ros tf2_echo odom base_link > log/go2-tf.txt || true
head -25 log/go2-tf.txt
timeout 6 ros2 topic echo /odom nav_msgs/msg/Odometry --once --field pose.pose.position
