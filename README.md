# ME332 Final Project — `robot_nav`

ROS 2 (Humble) package for a differential-drive robot with Gazebo simulation, SLAM and Nav2 navigation.

## Contents

```
src/robot_nav/
├── urdf/     # Xacro robot description (core links + Gazebo plugins)
├── launch/   # display / gazebo / slam / nav launch files
├── config/   # slam_toolbox and Nav2 parameter files
├── worlds/   # Gazebo world files
├── maps/     # Saved map (my_map.pgm / my_map.yaml)
└── rviz/     # RViz configs (placeholder)
```

World files:

- `worlds/my_world.world` — world used by `gazebo.launch.py`
- `worlds/me332_final_project_classic.world` — ME332 final project world (Gazebo Classic)
- `worlds/me332_final_project_ign.world` — ME332 final project world (Ignition)

## Requirements

- Ubuntu 22.04 with ROS 2 Humble
- Gazebo Classic, `navigation2`, `slam_toolbox`, `teleop_twist_keyboard`

```bash
sudo apt install ros-humble-navigation2 ros-humble-nav2-bringup \
  ros-humble-slam-toolbox ros-humble-gazebo-ros-pkgs \
  ros-humble-teleop-twist-keyboard ros-humble-xacro
```

## Build

```bash
colcon build
source install/setup.bash
```

## Run

Display the robot model in RViz:

```bash
ros2 launch robot_nav display.launch.py
```

Start the Gazebo simulation:

```bash
ros2 launch robot_nav gazebo.launch.py
```

Teleoperate (in another terminal):

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

SLAM mapping (with simulation running):

```bash
ros2 launch robot_nav slam.launch.py
```

Save the map:

```bash
ros2 run nav2_map_server map_saver_cli -f src/robot_nav/maps/my_map
```

Navigation using the saved map:

```bash
ros2 launch robot_nav nav.launch.py
```
