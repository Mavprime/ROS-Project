#!/usr/bin/env bash
# Run in a fresh Ubuntu 22.04 shell with ROS 2 Humble installed.
set -eo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
cd "$project"
source /opt/ros/humble/setup.bash
export PYTHONNOUSERSITE=1
python3 -c 'from scipy.spatial import cKDTree'
for package in controller_manager joint_state_broadcaster joint_trajectory_controller \
               position_controllers robot_state_publisher xacro nav2_bringup slam_toolbox; do
    ros2 pkg prefix "$package" >/dev/null
done
revision=fdac259518930c8f03e79189c4d0fdd00fc47483
cache="$project/build/me332_runtime"
mkdir -p "$cache"
touch "$cache/COLCON_IGNORE"
if [[ ! -e "$cache/current/ready" ]]; then
    work=$(mktemp -d "$cache/build.XXXXXX")
    mkdir "$work/debs" "$work/src"
    cd "$work/debs"
    # APT simulation only. The installed gz tools conflict with Classic.
    plan=(gazebo gazebo-plugin-base ros-humble-gazebo-ros ros-humble-gazebo-plugins
          ros-humble-gazebo-ros2-control)
    if dpkg-query -W -f='${Status}' gz-tools2 2>/dev/null | grep -q 'install ok installed'; then
        plan+=(gz-tools2-)
    fi
    apt-get --simulate --no-install-recommends install "${plan[@]}" > ../plan.txt
    awk '/^Inst /{print $2}' ../plan.txt | grep -vE -- '-dev(:amd64)?$' > ../packages.txt
    # Include these files in the private prefix even if already installed.
    printf '%s\n' gazebo gazebo-common gazebo-plugin-base libgazebo11 sdformat9-sdf \
        ros-humble-gazebo-ros ros-humble-gazebo-plugins ros-humble-gazebo-ros2-control \
        ros-humble-gazebo-msgs >> ../packages.txt
    sort -u -o ../packages.txt ../packages.txt
    if [[ -n "$ME332_DEB_CACHE" ]]; then
        while read -r pkg; do
            cp "$ME332_DEB_CACHE"/"${pkg%%:*}"_*.deb .
        done < ../packages.txt
    else
        xargs -a ../packages.txt apt-get download
    fi
    for file in *.deb; do dpkg-deb -x "$file" ../root; done
    cd "$work"
    if [[ -n "$ME332_GO2_REPO" ]]; then
        git -C "$ME332_GO2_REPO" archive "$revision" | tar -x -C src
    else
        git init -q --bare upstream.git
        git -C upstream.git fetch --depth=1 https://github.com/rahgirrafi/unitree-go2-ros2.git "$revision"
        git -C upstream.git archive "$revision" | tar -x -C src
    fi
    export CMAKE_BUILD_PARALLEL_LEVEL=2
    colcon build --base-paths src --executor sequential --packages-select \
        champ champ_msgs champ_base go2_description go2_config --cmake-args -DBUILD_TESTING=OFF
    echo "$revision" > ready
    ln -sT "$work" "$cache/current"
fi
cd "$project"
source tools/go2-env.bash
colcon build --symlink-install --packages-select robot_nav me332_go2
source install/local_setup.bash
ros2 pkg prefix me332_go2
gzserver --version || test "$?" -eq 255
