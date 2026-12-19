set -e
source docs/experiments/classic-env.sh
probe=$(cat log/go2-prefix)
debs=$(cat log/classic-prefix)/debs
set -x
cd "$debs"
apt-get -s --no-install-recommends install ros-humble-ecl-threads ros-humble-robot-localization ros-humble-gazebo-ros2-control gz-tools2- > ../go2-plan.txt
awk '/^Inst /{print $2}' ../go2-plan.txt | grep -vE -- '-dev(:amd64)?$' | sort -u > ../go2-packages.txt
comm -23 ../go2-packages.txt <(sort ../packages.txt) > ../go2-extra.txt
cat ../go2-extra.txt
xargs -r -a ../go2-extra.txt apt-get -o Acquire::Retries=1 download
while read -r pkg; do for f in "${pkg%%:*}"_*.deb; do dpkg-deb -x "$f" ../root; done; done < ../go2-extra.txt
cd "$probe"
export CMAKE_PREFIX_PATH="$classic_ros:$CMAKE_PREFIX_PATH"
export CMAKE_BUILD_PARALLEL_LEVEL=2
colcon build --executor sequential --packages-skip champ_teleop --cmake-args -DBUILD_TESTING=OFF
