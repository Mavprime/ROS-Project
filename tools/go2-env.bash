# Source this in a dedicated Bash shell after building. Keep Classic paths local.
project=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
overlay="$project/build/me332_runtime/current"
classic="$overlay/root"
if [[ ! -x "$classic/usr/bin/gzserver" || ! -f "$overlay/install/local_setup.bash" ]]; then
    echo "Run tools/setup-go2.bash from a fresh Humble shell first." >&2
    return 1
fi
source /opt/ros/humble/setup.bash
classic_ros=$classic/opt/ros/humble
export PATH="$classic/usr/bin:$PATH"
export AMENT_PREFIX_PATH="$classic_ros:$AMENT_PREFIX_PATH"
export LD_LIBRARY_PATH="$classic_ros/lib:$classic/usr/lib/x86_64-linux-gnu:$classic/usr/lib:$LD_LIBRARY_PATH"
export PYTHONPATH="$classic_ros/local/lib/python3.10/dist-packages:$PYTHONPATH"
export GAZEBO_INSTALL_PREFIX="$classic/usr"
source "$GAZEBO_INSTALL_PREFIX/share/gazebo/setup.sh"
export GAZEBO_MODEL_DATABASE_URI=
export GAZEBO_PLUGIN_PATH="$classic_ros/lib:$GAZEBO_PLUGIN_PATH"
export SDF_PATH="$classic/usr/share/sdformat9"
# Isolate Fast DDS from stale shared-memory endpoints after interrupted WSL runs.
# Use a domain below Linux's ephemeral port range and keep DDS local to WSL.
export FASTRTPS_DEFAULT_PROFILES_FILE="$project/tools/go2-udp.xml"
export ROS_DOMAIN_ID=82 ROS_LOCALHOST_ONLY=1 GAZEBO_MASTER_URI=http://127.0.0.1:11482
export LIBGL_ALWAYS_SOFTWARE=1 PYTHONNOUSERSITE=1
source "$overlay/install/local_setup.bash"
if [[ -f "$project/install/local_setup.bash" ]]; then
    source "$project/install/local_setup.bash"
fi
