# ME332 Go2 on ROS 2 Humble and Gazebo Classic

Run from the ROS-Project root in Ubuntu 22.04 Bash. The course launcher loads the packaged me332_final_project_classic.world. The wheeled demo has its own robot_nav launch files.

## Build once

Start with ROS 2 Humble Desktop and the Ubuntu and ROS package indexes configured. The build needs Git, build-essential, CMake, python3-colcon-common-extensions, python3-numpy, python3-scipy, python3-lxml and the following Humble packages. Package names below use the Ubuntu naming convention.

- ros-humble-xacro, ros-humble-robot-state-publisher
- ros-humble-ros2-control, ros-humble-ros2-controllers
- ros-humble-navigation2, ros-humble-nav2-bringup, ros-humble-slam-toolbox

Open a fresh WSL Bash shell. Run the following from a checkout with both project packages.

~~~bash
cd ~/ROS-Project
bash tools/setup-go2.bash
~~~

The setup script asks APT to simulate dependency resolution, downloads Classic packages and extracts them into build/me332_runtime. The removal entries in plan.txt belong to the simulation. The script needs no sudo. Keep system-wide Harmonic installed. The script builds champ, champ_msgs, champ_base, go2_description and go2_config from the pinned [Humble Go2 source](https://github.com/rahgirrafi/unitree-go2-ros2/tree/fdac259518930c8f03e79189c4d0fdd00fc47483). A second invocation reuses the compiled overlay. The optional ME332_GO2_REPO and ME332_DEB_CACHE variables accept a local Git checkout containing that commit and a matching directory of downloaded Jammy packages.

## Every terminal

~~~bash
cd ~/ROS-Project
source tools/go2-env.bash
~~~

This selects Classic 11, local ROS domain 182, Gazebo port 11482 and Ubuntu Python libraries for the shell. Use a fresh terminal for Harmonic. A warning about the extracted /opt/ros/humble prefix lacking local_setup files can occur during colcon builds. The environment script supplies its library paths.

## Map and navigate

**Terminal 1** starts the course simulator. The arm stays retracted for this trial. Omit gui:=true for server-only operation. Wait for “Go2 controllers active” and the upright stance.

~~~bash
ros2 launch me332_go2 course.launch.py arm:=true gui:=true
~~~

**Terminal 2** starts online SLAM and Nav2 on the same simulator.

~~~bash
ros2 launch me332_go2 navigation.launch.py
~~~

**Terminal 3** opens RViz with a map, laser scan, robot and navigation tools.

~~~bash
rviz2 -d /opt/ros/humble/share/nav2_bringup/rviz/nav2_default_view.rviz --ros-args -p use_sim_time:=true
~~~

Set Fixed Frame to map. Wait for the occupancy grid. Select Nav2 Goal and drag from (0, −3.55) toward decreasing y. After reaching the corner, drag from (−1.25, −3.60) toward decreasing x. The robot should follow the corridor and turn right around the end wall. Record the route in Gazebo and the planned path in RViz. Capture the action results and the actual final pose.

For precise goals use **Terminal 4** in place of clicking. Wait for each SUCCEEDED response before sending the next goal.

~~~bash
ros2 lifecycle get /bt_navigator
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose '{pose: {header: {frame_id: map}, pose: {position: {x: 0.0, y: -3.55}, orientation: {z: -0.70710678, w: 0.70710678}}}}'
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose '{pose: {header: {frame_id: map}, pose: {position: {x: -1.25, y: -3.60}, orientation: {z: -1.0, w: 0.0}}}}'
gz model -m go2 -p
ros2 run tf2_ros tf2_echo map base_footprint
~~~

Press Ctrl+C to end the TF monitor. Save each new map under its own filename.

~~~bash
ros2 run nav2_map_server map_saver_cli -f "log/course-$(date +%Y%m%d-%H%M%S)"
~~~

The estimator combines measured leg joint positions, predicted CHAMP stance phases, IMU attitude and lidar scan matching. Its planar frame is odom → base_footprint. A second transform adds body height and tilt to base_link. SLAM supplies map → odom. Gazebo /odom/ground_truth is a separate measurement stream. The Nav2 radius approximates the body. Keep the arm stowed during navigation and check swept clearance at corners.

## Grasp the red ball

Stop navigation, RViz and the simulator with Ctrl+C in their terminals. Start a new simulation for this trial. The heading puts the target inside the Cartesian arm workspace.

**Terminal 1**

~~~bash
ros2 launch me332_go2 course.launch.py arm:=true heading:=0.25 gui:=true
~~~

In Gazebo select go2 in the model tree and zoom to a side view with the red sphere and both jaws visible. Wait for the robot to stand, then start recording before running **Terminal 2**.

~~~bash
ros2 control list_controllers
gz model -m target_red_ball -p
ros2 run me332_go2 pick_ball.py --ros-args -p use_sim_time:=true
gz model -m target_red_ball -p
sleep 3
gz model -m target_red_ball -p
~~~

Check that the joint broadcaster, leg effort controller and arm controller are active. The arm extends and aligns across the body, lowers, closes the hooked jaws, and lifts. The third number printed by gz model is the ball centre height in metres. Capture the ball on the ground, the closed jaws, and a sustained raised hold with a visible gap below the sphere. This is a known-position pickup using the world coordinates (0.95, 0.30) and estimated body pose. It assumes a fresh start, an empty arm and the original sphere position. The arm uses physical collisions and a position controller. Each pickup test starts from a new simulation.

## Manual velocity and sensor checks

Use a fresh default course launch for a separate manual walk. A zero Twist stops CHAMP. Send it immediately after a manual command, including after interrupting a publisher.

~~~bash
ros2 topic pub -r 10 -t 20 /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 0.15}}'
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist '{}'
ros2 topic echo /odom --once --field pose.pose
gz model -m go2 -p
ros2 topic echo /scan --once --field header
ros2 run tf2_ros tf2_echo odom laser_link
~~~

Stop the simulator with Ctrl+C in Terminal 1 after recording.
