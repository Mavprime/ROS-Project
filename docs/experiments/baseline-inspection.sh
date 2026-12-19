set +u
source /opt/ros/humble/setup.bash
source install/setup.bash
set -x
export ROS_DOMAIN_ID=182 ROS_LOCALHOST_ONLY=1 GZ_PARTITION=me332_baseline_$$
rosdep check --from-paths src --ignore-src
colcon build --event-handlers console_direct+
timeout 12 ros2 launch robot_nav nav.launch.py
timeout 12 ros2 launch robot_nav gazebo.launch.py
for f in "world files"/*.world; do gz sdf -k "$f"; done
world='world files/me332_final_project_ign.world'
gz sim -s -r "$world" >log/course-server.log 2>&1 &
server=$!
trap 'kill -INT "$server" 2>/dev/null; wait "$server" 2>/dev/null || true' EXIT
for i in {1..20}; do gz service -l | grep -q /world/default/scene/info && break; sleep 1; done
gz service -s /world/default/scene/info --reqtype gz.msgs.Empty --reptype gz.msgs.Scene --timeout 6000 --req '' | grep '^  name:' | head -40
timeout 6 gz topic -e -t /world/default/stats -n 2 | head -60
cat log/course-server.log | head -40
