set -e
source docs/experiments/classic-env.sh
probe=$(cat log/go2-prefix)
cd "$probe"
set -x
# This probe excludes the foot-contact publisher and its Gazebo development headers.
# Install the upstream launch/config/world assets for this out-of-tree trial.
python3 - <<'PY'
from pathlib import Path
import subprocess
p=Path('src/go2/champ/champ_gazebo/CMakeLists.txt')
src=subprocess.check_output(['git','-C','src/go2','show','HEAD:champ/champ_gazebo/CMakeLists.txt']).decode()
a=src.index('find_package(rclcpp')
b=src.index('install(PROGRAMS')
c=src.index('include_directories(')
d=src.index('install(DIRECTORY launch')
e=src.index('ament_export_include_directories')
p.write_text(src[:a]+src[b:c]+src[d:e]+'ament_package()\n')
PY
sed -i "/^            contact_sensor$/d" src/go2/champ/champ_gazebo/launch/gazebo.launch.py
export CMAKE_PREFIX_PATH="$classic_ros:$CMAKE_PREFIX_PATH"
colcon build --executor sequential --packages-select champ_gazebo champ_bringup --cmake-args -DBUILD_TESTING=OFF
git -C src/go2 diff --stat
