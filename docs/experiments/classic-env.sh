# Source from the project root in a WSL Bash terminal.
source /opt/ros/humble/setup.bash
source install/setup.bash
classic_root=$(cat log/classic-prefix)/root
classic_ros=$classic_root/opt/ros/humble
export PATH=$classic_root/usr/bin:$PATH
export AMENT_PREFIX_PATH=$classic_ros:$AMENT_PREFIX_PATH
export LD_LIBRARY_PATH=$classic_ros/lib:$classic_root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH
export PYTHONPATH=$classic_ros/local/lib/python3.10/dist-packages:$PYTHONPATH
export GAZEBO_INSTALL_PREFIX=$classic_root/usr
source "$GAZEBO_INSTALL_PREFIX/share/gazebo/setup.sh"
export GAZEBO_MODEL_DATABASE_URI=
export GAZEBO_PLUGIN_PATH=$classic_ros/lib:$GAZEBO_PLUGIN_PATH
export SDF_PATH=$classic_root/usr/share/sdformat9
export ROS_DOMAIN_ID=182 ROS_LOCALHOST_ONLY=1 GAZEBO_MASTER_URI=http://127.0.0.1:11482
export LIBGL_ALWAYS_SOFTWARE=1
export LD_LIBRARY_PATH=$classic_root/usr/lib:$LD_LIBRARY_PATH
