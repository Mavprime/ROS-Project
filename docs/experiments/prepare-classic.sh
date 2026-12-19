# Run from the project root. Extract distribution packages without installing them.
set -e
project=$PWD
prefix=$(mktemp -d /tmp/me332-classic.XXXXXX)
mkdir -p log "$prefix/debs" "$prefix/root"
cd "$prefix/debs"
apt-get -s --no-install-recommends install gazebo ros-humble-gazebo-ros ros-humble-gazebo-plugins gz-tools2- > ../plan.txt
awk '/^Inst /{print $2}' ../plan.txt | grep -vE -- '-dev(:amd64)?$' > ../packages.txt
xargs -a ../packages.txt apt-get download
for f in *.deb; do dpkg-deb -x "$f" ../root; done
echo "$prefix" > "$project/log/classic-prefix"
