# ME332 local lab journal

## Recovery · 19 Dec 2026
Shared main f8feafe matched origin/main after git pull --rebase. Tracked files clean, LF confirmed. docs/ and world files/ untracked. No live Gazebo or ROS simulation process seen at recovery. Original logs, scripts, map and plot are in this directory. The recovery folder preserves supplementary launch logs and the temporary checkout diff. Git identity and system installs retained.

Ubuntu 22.04.5 WSL, Humble. Gazebo Harmonic 8.15.0 is installed. APT would remove Harmonic components if forced to install Classic. Classic 11.10.2 and ROS plugins were extracted using apt-get download and dpkg-deb under /tmp/me332-classic.ZJpSHp. CHAMP checkout and compiled workspace /tmp/me332-go2.Pyl3Ov uses rahgirrafi/unitree-go2-ros2 fdac259518930c8f03e79189c4d0fdd00fc47483. log/classic-prefix and log/go2-prefix store these paths. Temporary paths can expire. The root build/, install/ and log/ contain the wheeled build.

### Recovered experiments
Run from ~/ROS-Project in fresh WSL Bash shells. Each named .sh contains exact commands, matching .log records observations. Check prefixes before using the original scripts. Replay in a new log file to preserve measurements.

- baseline-inspection.sh — expect a successful build and simulation. Build passed. Original launch failed on missing gazebo_ros. Both SDF checks passed. Harmonic loaded the official Ignition world, including targets and markers, with iterations increasing from 3487 to 3588.
- wheel-slam.sh — expect forward displacement and map generation. Passed with isolated Classic. Gazebo x changed from -0.000117 to 0.680748 m. Final ROS x was 0.680593 m. Recounted 157 by 157 map at 0.05 m per pixel, 12329 free, 451 occupied, 11869 unknown. Partial coverage only.
- wheel-navigation.sh — goal (2.8, -2.1) beyond the pillar in my_world. Nav2 SUCCEEDED. Recomputed final world error 0.268 m, slightly beyond 0.25 m if interpreted in world coordinates. navigation-evidence.sh plots 18 discrete samples. No continuous collision trace.
- go2-first-spawn.log — failed, inverted. go2-assisted-start.sh — assisted placement, excluded from cold-start evidence. go2-stance.sh initialized joints. go2-cold-start-1.log and go2-course.log both show upright walking and stopping in the supplied Classic maze. Planar distance 0.7912 and 0.7996 m. Two-second stop displacement 0.87 and 1.18 mm. Initial drift varied. The repeat completed with ground truth (-0.3157,-1.1157,0.2160), /odom zero, TF (0,0,0.426). Odometry failed. Contact sensor excluded during original build.
- Visual confirmation, recordings and final submission material pending. The manual sets the grading criteria. The 2025 slides are a demonstration reference.

### Checklist
- [x] Recover baseline, both world variants and experimental Go2 motion
- [ ] Repeatable controlled start, walk, turn, stop, odometry and TF in integrated package
- [ ] Go2 mapping and autonomous navigation in official world
- [ ] Original arm with at least 3 DOF, reach and grasp
- [ ] Report, team contribution record if applicable and seven-minute defense with video
- [ ] Bonuses deferred until mandatory work is verified

Current work — isolated Classic integration. Preserve the original wheeled package. Verify foot-contact input, estimator and transforms before navigation.

## Integrated motion trial 1
Added src/me332_go2 and tools/go2-env.bash. The first switch attempt hit the Humble CLI timeout conversion bug (log/integrated-2.log). activate.py now sends the typed controller service request before unpausing. A single GazeboSystem initializes all 12 joints. The estimator uses measured joint positions, CHAMP predicted stance and IMU orientation. Ground truth is a separate, noise-free Gazebo P3D stream. No package manager changes.

    source tools/go2-env.bash
    colcon build --packages-select me332_go2 --symlink-install
    bash docs/experiments/motion.sh motion-1

See motion-1.log and motion-1.launch.log. Passed spawn, stand, walk, turn, hold, 720 finite scan rays and TF lookup. Standing (0.0007,0.0094), stopped (0.0044,-0.6489), turn -1.5322 to -0.5831 rad. Final 2 s drift 1.2 mm. Leg odometry moved but missed the stop by 0.135 m. Add scan correction before testing navigation. Gazebo GUI confirmation pending.

## Lidar correction and repeat cold start
Command: bash docs/experiments/motion.sh motion-2 | tee docs/experiments/motion-2.summary
Added IMU-aligned point-to-line scan correction with Ubuntu python3-scipy and python3-numpy in the isolated shell. Repeated cold start passed. Measured 0.668 m forward motion, 0.951 rad heading change, 1.5 mm final two-second drift. Estimated planar error 8.9 mm at stop and 12.2 mm at hold using the latest received samples. Laser and both base TF lookups succeeded. CHAMP stance flags are gait predictions. Gazebo P3D is used exclusively by the measurement script. Next test is live mapping and autonomous navigation.

## Go2 SLAM and Nav2
Added navigation.launch.py, reusing robot_nav SLAM and Nav2 settings with Go2 footprint and dynamics overrides. bash docs/experiments/nav-1.sh nav-1 mapped but the CLI action client timed out on acknowledgement. Replaced the probe with a persistent rclpy action client. Ran bash docs/experiments/navigation.sh nav-2 2>&1 | tee docs/experiments/nav-2.log. Expected first corridor goal (0,-2.1) in map and an occupied and free grid. Nav2 result 4 SUCCEEDED. After 2 seconds Gazebo (-0.043173,-2.00111) and odometry (-0.03945,-1.99594). World goal error 0.108 m. Saved nav-2-map.pgm and YAML, 154 by 131 at 0.05 m. Reference stream saved in nav-2.action.log. This verifies a corridor goal. Full maze and obstacles still need trials.

## Clean build and independent arm axes
ME332_DEB_CACHE="$(cat log/classic-prefix)/debs" ME332_GO2_REPO="$(cat log/go2-prefix)/src/go2" bash tools/setup-go2.bash 2>&1 | tee docs/experiments/setup.log
Built five dependencies from the pristine pinned Git archive, then robot_nav and me332_go2. New workspace-local prefix build/me332_runtime/current. Apt simulation only. Stock checkout and Classic files retained. Download path still to check. Added an original optional XYZ arm, position controller and two hooked sliding jaws. Ran the following with the clean overlay.

    source tools/go2-env.bash
    ros2 launch me332_go2 course.launch.py arm:=true heading:=0.25
    ros2 control list_controllers
    ros2 topic pub --once /arm_controller/commands std_msgs/msg/Float64MultiArray '{data: [0.3, 0.05, -0.1, 0.02, 0.02]}'
    ros2 topic echo /joint_states --once --field position

All three controllers active (arm-start.log). Measured [0.299988, 0.050009, -0.099994, 0.020017, 0.019983] m. Arm joint tracking passed. The next experiment observes the dynamic 20 g sphere during and after jaw closure and lift.

## First autonomous pick
bash docs/experiments/pick.sh pick-1 2>&1 | tee docs/experiments/pick-1.log
Arm tracking passed, physical hold FAILED. Ball rose from 0.045 to 0.102 m then escaped longitudinally and rolled back to the ground. Add end stops and repeat. The controller targets the published world coordinates using estimated base pose and IMU, with no target pose feedback or attachment.

## Grasp and long corridor trial
bash docs/experiments/pick.sh pick-2 2>&1 | tee docs/experiments/pick-2.log
With front and rear end stops, the sphere centre rose from 0.045 to 0.229063 m and remained at 0.228998 m after three seconds of wall time. Pass for autonomous physical lift and hold of a known target in a fresh arm-enabled session. Trailing tf2_echo hit a closed output pipe after its first valid transform. The probe now saves its complete output separately. No visual confirmation or camera-based detection yet.

bash docs/experiments/navigation.sh corner-1 0 -3.55 -1.57079633 2>&1 | tee docs/experiments/corner-1.log
Failed. Sparse observations beyond 2.4 m left unobserved cells blocking the planner. Repeat with the baseline allow_unknown setting for online exploration, leaving obstacle layers enabled.

## Two-goal navigation on the clean runtime
bash docs/experiments/navigation.sh corner-2 0 -3.55 -1.57079633 2>&1 | tee docs/experiments/corner-2.log
Both actions returned SUCCEEDED. P3D at first result (-0.0271, -3.4153) for (0,-3.55). The robot turned past the wall at y=-3.0. After settling at the second goal (-1.25,-3.60), gz model reported (-1.1461,-3.6193) with error 0.106 m. Map and reference series in corner-2* files. This tests part of the official maze. The distant goal marker (-6,-6) remains untested.

## Repeat pick and arm-equipped route
bash docs/experiments/pick.sh pick-3 2>&1 | tee docs/experiments/pick-3.log
Repeated autonomous grip from cold start. Sphere z=0.229155 m just after lift, 0.229057 m after holding. Measured base_link to lift translation (1.002,0.044,-0.020) m. Passed.
ME332_ARM=true bash docs/experiments/navigation.sh corner-arm 0 -3.55 -1.57079633 2>&1 | tee docs/experiments/corner-arm.log
Failed with the retracted arm. Its vertical rail crosses the initial 0.18 m laser plane at x=0.4, causing a self-obstacle. The next run raises the scan plane to 0.48 m above the body and adjusts IMU projection.

## Combined navigation
ME332_ARM=true bash docs/experiments/navigation.sh corner-arm2 0 -3.55 -1.57079633 2>&1 | tee docs/experiments/corner-arm2.log
With the 0.48 m sensor mast the arm-equipped Go2 completed both actions in the official course world, mapping 155 by 155 cells at 0.05 m. Logs include actual pose samples and Nav2 results. Recheck pick, motion, odometry and TF with the final scan height.

## Final mast and physical trials
bash docs/experiments/pick.sh pick-final 2>&1 | tee docs/experiments/pick-final.log
bash docs/experiments/motion.sh motion-final 2>&1 | tee docs/experiments/motion-final.summary
Pick passed with a 0.045 to 0.228457 m centre height after holding. Explicit TF at lift (1.002,0.045,-0.020) relative to base_link. The separate walk measured 0.676 m, turn 0.949 rad, 1.14 mm drift between halt and hold. Planar errors 18.3 mm at stop and 14.7 mm at hold. Corrected an ExternalShutdownException traceback seen only after the test harness requested shutdown. The scan projection now reads the sensor height from the robot description.

## Current checkpoint · resume here

**Current phase** — mandatory simulation demonstrations have headless evidence. Collect visual confirmation next. For a fresh session read this file, then src/me332_go2/README.md. The README contains the exact WSL terminal setup, interactive Gazebo and RViz controls, capture checklist and teammate bootstrap. All lab records under docs/experiments are local. Nothing staged, committed or pushed. Keep the two supplied directories.

- [x] Recover original demonstrations, check the working tree, synchronize main and preserve baseline files.
- [x] Repeatable Go2 cold start, standing, walking, stopping and turning. Final motion trial, 0.6764 m, 54.35 degrees, final 2 s drift 1.14 mm. Measured from P3D. The controller also translates during a turn.
- [x] Separate odometry and TF. Final motion log latest-sample planar disagreement RMS 19.3 mm, maximum 48.0 mm. These are asynchronous sampled comparisons with rounded log coordinates. Body height is estimated relative to the feet and can differ from world z. The ground-truth stream is absent from the estimator and control inputs.
- [x] Mounted arm, SLAM and autonomous Nav2 around the first corner in the official maze. See corner-arm2.log, corner-arm2.action.log, corner-arm2.turn.log and corner-arm2-map.yaml. Two SUCCEEDED results and 408 reference samples. Final settled (-1.13912,-3.60385), error 0.111 m from requested (-1.25,-3.60). Map 155 by 155 at 0.05 m, 6748 free cells, 542 occupied and 16735 unknown.
- [x] Original Cartesian arm, controlled reach, lateral alignment, lift and two jaws. Known-position physical grasp passed in pick-2, pick-3 and pick-final after correcting the first failed gripper. Final ball centre 0.228457 m after 3 wall seconds. The autonomous pick and navigation are separate starts. The controller checks joints. Ball retention was measured externally.
- [ ] Human confirmation of GUI appearance and video. Record a wide view of the official course, the Nav2 turn and the sustained grasp in one close-up. Include plots, action output and a frame showing the object clear of the ground. A route to the distant goal marker, autonomous visual recognition, carrying an object through the course and bonus tasks have no verification here.
- [ ] Project report, slides, video and contribution statement as applicable. Use the official PDF and course reporting template. Keep the slide-and-video presentation within seven minutes.

### Commands to reproduce locally

Use fresh shells in ~/ROS-Project. tools/setup-go2.bash uses build/me332_runtime/current, independent of /tmp. The clean build used cached debs and git archive from the recovered checkout. Fresh network bootstrap on a different machine remains unverified. The second invocation rebuilt both project packages using the persistent cache. Use unique run names for future evidence. Each launch harness owns its process group. Run one scenario at a time.

    git status -sb
    bash tools/setup-go2.bash
    bash docs/experiments/motion.sh motion-repeat
    ME332_ARM=true bash docs/experiments/navigation.sh corner-repeat 0 -3.55 -1.57079633 2>&1 | tee docs/experiments/corner-repeat.log
    bash docs/experiments/pick.sh pick-repeat 2>&1 | tee docs/experiments/pick-repeat.log
    PYTHONNOUSERSITE=1 python3 docs/experiments/evidence.py

The last command reads the archived runs specified in evidence.py. It produces go2-evidence.png. The chart combines separate measured experiments. The ball plot uses sample order because gz model queries are irregularly spaced. No screenshot or video has been represented by the plot.

For GUI replay use the package README. In place of the two CLI goals, the local action client used in the successful trial can be run in Terminal 4. Wait for the first status 4 before the second call.

    python3 docs/experiments/goal.py 0 -3.55 -1.57079633
    python3 docs/experiments/goal.py -1.25 -3.6 -3.14159

### Files and diagnostics

New project files are src/me332_go2/{package.xml,CMakeLists.txt,README.md}, launch/{course,navigation}.launch.py, scripts/{activate,leg_odometry,pick_ball}.py, urdf/{course.xacro,arm.xacro,clock.yaml}, config/arm.yaml and tools/{setup-go2.bash,go2-env.bash}. Recovered history lives under docs/experiments and recovery/. Dependency list is build/me332_runtime/current/packages.txt. Prefix directories and project build artifacts are ignored by Git.

Regression commands were bash tools/setup-go2.bash, bash docs/experiments/motion.sh confirm and bash docs/experiments/shutdown.sh. Background SIGINT initially raced ROS context shutdown, then one background shell inherited ignored SIGINT. An explicit Python handler now interrupts spin before teardown. Both modes returned /odom and shut down cleanly in shutdown-check.log. During startup a transient TF lookup can precede discovery. Nav2 runs also logged a minimum laser range warning at 0.1 m and default goal checker selection. Check actual later samples and action status.
