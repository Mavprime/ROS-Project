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
- [x] Repeatable controlled start, walk, turn, stop, odometry and TF in integrated package
- [x] Go2 mapping and autonomous navigation in official world
- [x] Original arm with at least 3 DOF, reach and grasp
- [ ] Report, team contribution record if applicable and seven-minute defense with video
- [x] Recorded gesture and synthesized speech response. See 20 Dec logs.
- [x] Autonomous stair crossing and voice-triggered red delivery (delivery03). Live input previously demonstrated by user.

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
- [ ] Human confirmation of GUI appearance and video. Record a wide view of the official course, the Nav2 turn and the sustained grasp in one close-up. Include plots, action output and a frame showing the object clear of the ground. See the 20 Dec entries for the distant marker and bonus trials. Visual object recognition and transport through the maze are untested.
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

## Full maze with arm | 20 Dec
PASS. All five Nav2 goals to (-6,-6) succeeded on a cold start with SLAM. Gazebo (-6.05381,-5.77287), 0.233 m from centre, inside 0.30 m goal marker. Map 168 x 170. Existing pick-{2,3,final} logs cover repeatable known-pose grasp. Added scripts/maze.py, CMake install and action dependencies. Replay from repo root in Bash using a fresh label to preserve full1.* evidence.
```
source tools/go2-env.bash
colcon build --symlink-install --packages-select me332_go2
bash docs/experiments/full.sh full2 2>&1 | tee docs/experiments/full2.log
```
Next test spoken tasks, hand gestures, then a separate stair course.

## Speech and hands | 20 Dec
- PASS for offline task execution from synthesized English speech. "Please pick up the red ball" -> physical grasp, Gazebo ball centre 0.045 to 0.228581 m and still 0.227923 m on follow-up (speech-hand.log). The first video missed detection at confidence 0.45. Maze speech dry run mapped "please guide me through amazed at the finish" to maze despite an ASR error. Voice-triggered full route untested.
- PASS for recorded hand input at 0.40 detection threshold (hands1.log). On the two original WHC videos, frames 224 and 480 triggered crouch then stand, body z 0.237073 -> 0.180316 -> 0.236623 m. Live devices and wave approach unverified. Use a fresh run for each task, keep the arm retracted during gesture testing.
- Added tools/interact.py, interact.html and setup-interaction.bash. Isolated packages, Vosk model, eSpeak test fixture and public test clips in build/interaction (ignored). No system changes. Clips from https://github.com/PINTO0309/WHC . Recreate fixtures only if missing, from repo root.
```
source tools/go2-env.bash
bash tools/setup-interaction.bash
(
cd build/interaction
curl -fLsS https://github.com/user-attachments/assets/c6b38d56-48b7-4609-bae1-f607c21ba423 -o wave.mp4
curl -fLsS https://github.com/user-attachments/assets/7e9f8763-839f-46d2-98b1-320170f8ed10 -o wave2.mp4
apt-get download espeak-ng
dpkg-deb -x espeak-ng_*.deb tts
tts/usr/bin/espeak-ng -v en-us -s 140 -w pick.wav "please pick up the red ball"
ffmpeg -nostdin -loglevel error -i pick.wav -ar 16000 -ac 1 pick16.wav
tts/usr/bin/espeak-ng -v en-us -s 135 -w maze.wav "please guide me through the maze to the finish"
ffmpeg -nostdin -loglevel error -i maze.wav -ar 16000 -ac 1 maze16.wav
)
python3 tools/interact.py --dry-run --wav build/interaction/maze16.wav
bash docs/experiments/interaction.sh
bash docs/experiments/hand.sh
```
For live testing use ros2 launch me332_go2 course.launch.py gui:=true arm:=true heading:=0.25 for pick or gui:=true alone for gestures. In a second sourced shell run python3 tools/interact.py then open http://localhost:8765 on Windows. Record both gesture and robot or spoken request and lift. Next check stairs.

## Bonus follow-up | 20 Dec
- Local server dry run passed PCM and two JPEG sequences using 640 x 480 at quality 95 (http2.log). The earlier 560 px downsample missed a hand. Run bash docs/experiments/http.sh with the server stopped. Windows live devices still require user testing.
- Added optional bring_closer to scripts/pick_ball.py and spoken intent to tools/interact.py. Partial. bring1.log and bring2.log show rolling after release even with lower release height. With an added pause, bring3.log shows the spoken task lifted to z=0.22852 m, carried from (0.95,0.30) to (0.654,0.222), released and retracted. Ball returned to z=0.045 but continued rolling to (0.482,0.633). Use the simple lift for stable demonstration. No visual object detection.
```
(cd build/interaction && tts/usr/bin/espeak-ng -v en-us -s 135 -w bring.wav "please bring the red ball closer and put it down" && ffmpeg -nostdin -loglevel error -i bring.wav -ar 16000 -ac 1 bring16.wav)
bash docs/experiments/bring.sh
```
- Separate worlds/stairs.world, launch/course.launch.py stairs flag, CMake and tools/stairs.py. Three 0.10 m rises and drops, 0.48 m treads, 0.96 m top, three different colored targets. FAIL crossing. From repo root run bash docs/experiments/stairs.sh for current climb4 settings. First riser x=0.72, last edge x=3.60. climb1.log 0.29 m height and 0.38 s stance stalled, climb2.log 0.335 m and 0.29 s fell, climb3.log IMU posture compensation fell, climb4.log 0.29 m and 0.62 s support with tilt cutoff ended upright at x=0.675. Wheel-free leg odometry advanced to 4.05 m during slip. Only Gazebo measurements count for completion. Next investigate terrain-aware rear foot placement and slip detection. No combined stair delivery.
- All test logs are local. No push or commit. For visual maze evidence start ros2 launch me332_go2 course.launch.py arm:=true gui:=true then ros2 launch me332_go2 navigation.launch.py and ros2 run me332_go2 maze.py in two other sourced shells. Record the 5 successes and overhead goal position.

## 20 Dec | stairs and manipulation continuation from 496ddff
- Synced main with git pull --rebase, already current. No system installation. Working baseline remains the default. Build from ~/ROS-Project after source tools/go2-env.bash with colcon build --symlink-install --packages-select me332_go2.
- PASS, stairs. crawl01–03 fell during transitions. crawl04.log completed the original 3 up and 3 down staircase in 165 simulated seconds. Final gz model -m go2 -p reported 4.08193 0.006284 0.29118 -0.0022 0.00817 0.006281. The last edge is x=3.60 m. The new crawl launch mode replaces CHAMP joint commands with inverse kinematics, weight transfer and explicit footholds. Uses known stair layout and Gazebo base pose as localization feedback. Only the physical joint controller actuates the robot. No object or robot pose writes.
- PASS, contained release. red01.log, red centre from (0.95,0.30,0.045) to (0.7013,0.2958,0.045) six seconds after home, 0.089 m from the target. New optional passive 0.22 m square receiving frame. No free-floor rolling fix claimed. The original world file is untouched.
- Reproduction commands from repo root, each with a fresh label. The earlier crawl04 run used python3 tools/crawl.py --ros-args -p use_sim_time:=true. Red trial used an isolated ROS domain 185 and port 11485 instead of the script default 184/11484.
```
bash docs/experiments/crawl.sh repeatCrawl crawl:=true
bash docs/experiments/transfer.sh repeatRed red
```
- New controller tools/crawl.py, launch/course.launch.py flags, scripts/transfer.py, receiver.sdf, install/dependency changes and local harnesses. Green/blue trials 01–05 included a missing executable bit, grip slip, approach timeout and excessive contact force. delivery01 module path corrected. delivery02 carried the ball to (4.744,0.555) but exceeded the 5 mm vertical tracking tolerance at release. Next verify corrected delivery and compliant pads.

### Voice-triggered crossing and release
PASS delivery03.log. Synthesized English request recognized as "please carry a red ball over a staircase". The mission starts the Go2 at (-0.06,0.55) facing +x before physics starts, in line with the original red ball (0.38,0.55). The physical arm picked up the sphere. Measured sphere z=0.510 at x=2.074 over the crest. After descent and release it stayed at (4.74637,0.615083,0.045) over three readings at 2 s intervals, 65 mm from the receiver centre. Arm returned to zero, final Go2 (4.091,0.563,0.218), roll -0.0075 rad or less in magnitude. Uses simulator base pose feedback, fixed world coordinates and a passive receiving rim, no pose commands or attachments. The microphone version of this new request is untested. ASR can mishear "stairs", so use the tested phrasing. Replay with the existing local WAV, or create it if missing with the extracted eSpeak.
```
source tools/go2-env.bash
(cd build/interaction && tts/usr/bin/espeak-ng -v en-us -s 125 -w request.ezDv.wav.raw "please carry the red ball over the staircase" && ffmpeg -nostdin -loglevel error -i request.ezDv.wav.raw -ar 16000 -ac 1 request.ezDv.wav)
bash docs/experiments/mission.sh repeatDelivery mission:=true
```
Live view in two sourced shells. Run ros2 launch me332_go2 course.launch.py mission:=true gui:=true then python3 tools/interact.py --wav build/interaction/request.ezDv.wav or python3 tools/interact.py and use Speak at http://localhost:8765 . Capture the pickup, loaded crest, descent, release and retraction. No changes to speech recognition or the interface. Added only mission dispatch to tools/interact.py.

### Cylinder, cube and pickup after walking
- PASS with passive fixtures. No direct floor pickup claim for blue or green. Their original 90 mm dimensions, masses and x/y are unchanged. fixture:=green or fixture:=blue creates a temporary copy of the official Classic world, puts that object on a 45 mm high stand before spawn and equips the arm with lower hooks. World source, robot_nav, Harmonic and default launch unaffected. Target coordinates are known. Robot localization uses simulated base pose and orientation, not object tracking.
- green10.log. Max sampled centre z 0.196355 m from 0.090. Horizontal displacement 0.276 m. Final (0.211604,0.688358,0.044994) with no measurable drift in the three final readings.
- blue10.log. Go2 from (-0.00862,-0.006014) to (0.3694,0.3300) before grip, 0.506 m. Max sampled cube z 0.178648 from 0.089992. Displacement 0.262 m. Final (0.772753,0.656943,0.044999) with under 0.1 mm drift across final readings. Trials 06/07 had tip/slip on the floor. 08/09 invalid due to overlapping shutdown and temporary world lifetime. Repaired by retaining launch's temporary world until exit. The 10 runs used isolated ROS domains 189 and 190 and Gazebo ports 11489 and 11490, respectively. Use the default test domain sequentially.
- Graphical replays below from repo root, one at a time. Use a new label on subsequent runs. GUI capture is pending. For the cube capture the walk before extension, then object clearance and the retracted gripper. For stairs use crawl:=true to avoid the earlier CHAMP gait.
```
GUI=true bash docs/experiments/crawl.sh viewing1 crawl:=true
GUI=true bash docs/experiments/transfer.sh viewing2 green
GUI=true bash docs/experiments/transfer.sh viewing3 blue
GUI=true bash docs/experiments/transfer.sh viewing4 red
GUI=true bash docs/experiments/mission.sh viewing5 mission:=true
```
Next if needed, verify graphical replay and direct floor pickup of upright parts. No repeatability claim from single completed runs.

## 20 Dec | manual recording regression after 496ddff

- Local 15:45 and 15:47 ROS logs show /spawn_entity discovery timed out after the URDF arrived. The missing controller manager followed the missing model. Reproduced in guiDiag01 with both Gazebo ROS plug-ins mapped. Fresh domain (guiDiag02) and loopback UDP on original domain (guiDiag03, GUI) both restored spawn. Evidence isolates ROS discovery, without proving the exact stale resource. tools/go2-env.bash now uses Fast DDS UDP on loopback, ROS domain 82, same isolated Classic master 11482. Source again in **every** WSL shell including the interaction server. No system changes.
- course.launch.py checks the Gazebo port and waits for spawn success before the controller spawner. activate.py publishes the ready mode. demo_session.py checks the mode before pick, transfer or navigation. navigation:=true includes SLAM/Nav2. maze.py checks /bt_navigator lifecycle before submitting a goal. Earlier manual Nav2 logs had no map transform. guiNoNav01.log rejected missing Nav2 and an incompatible pick. Recorded gesture response still moved body z to 0.181 and 0.237 m.
- idle68.log measured base x drifting from -0.077 to -0.049 m in 58 seconds, approaching the delivery arm's -0.020 m near limit. GUI pickup, fixtures and delivery start paused after settling and resume on matching commands. guiBrowser01.log shows identical start poses across 10 s and rejects the wrong mission. HTTP server now polls long commands, returns progress and prevents duplicate starts. Tested a reset connection followed by HTTP 200, busy POST 409 and synthesized pick request. Physical red centre z 0.045 to 0.227 m and 0.225 m after 3 s. See guiBrowser01.http.log.
- GUI delivery passed. GUI=true bash docs/experiments/mission.sh guiDelivery01 mission:=true used the saved WAV. Go2 crossed the 3+3 steps and retracted, ended x=4.0904 y=0.5583 m. Ball ended at (4.75044,0.531175,0.045), 19 mm from receiver centre, still moving slightly within the rim. No claim of a stationary free-floor ball. Tests used Gazebo telemetry with gzclient enabled, no screen recording or live-device confirmation.
- Manual GUI commands from ~/ROS-Project in fresh Bash terminals. Run source tools/go2-env.bash in each. Stop previous launch with Ctrl+C and wait until shutdown before switching. Wait for Go2 controllers active. Leave automatic hold paused.
```
# Terminal 1, choose ONE
ros2 launch me332_go2 course.launch.py gui:=true
ros2 launch me332_go2 course.launch.py gui:=true arm:=true navigation:=true
ros2 launch me332_go2 course.launch.py gui:=true arm:=true heading:=0.25 tray:=true
ros2 launch me332_go2 course.launch.py gui:=true arm:=true heading:=1.26 fixture:=green
ros2 launch me332_go2 course.launch.py gui:=true arm:=true heading:=0.73 fixture:=blue
ros2 launch me332_go2 course.launch.py gui:=true crawl:=true
ros2 launch me332_go2 course.launch.py gui:=true mission:=true

# Terminal 2, corresponding command in the same order
python3 tools/interact.py
ros2 lifecycle get /bt_navigator  # wait for active before maze.py
ros2 run me332_go2 maze.py
ros2 run me332_go2 pick_ball.py --ros-args -p use_sim_time:=true
ros2 run me332_go2 transfer.py --ros-args -p use_sim_time:=true -p target:=green
ros2 run me332_go2 transfer.py --ros-args -p use_sim_time:=true -p target:=blue
ros2 run me332_go2 crawl.py --ros-args -p use_sim_time:=true
ros2 run me332_go2 transfer.py --ros-args -p use_sim_time:=true -p target:=mission
```
For HTTP voice use python3 tools/interact.py instead of running the matching task directly. Refresh http://localhost:8765 on Windows and press Speak. Use "Please pick up the red ball", "Please carry the red ball over the staircase" or "Guide me through the maze to the finish" in the corresponding session. For the short red transfer use the red launch and target:=red with transfer.py. Start fresh after each manipulation.

- Maze. guiMaze01 reached two goals then timed out with controller progress errors. guiMaze02 without arm had repeated GridBased planning failures on goal one. Kept the previously successful arm setup, set Go2 DWB min_speed_xy=0.095, min_speed_theta=0.20 and xy_goal_tolerance=0.16. guiMaze03.log and .csv show all 5 SUCCEEDED in 125 seconds. Final Gazebo (-6.02712,-5.76764), 0.234 m error. Use the arm-mounted launch above. One full success with new tuning, no guarantee every SLAM run is identical.
- GUI=true bash docs/experiments/transfer.sh guiGreen01 green and GUI=true bash docs/experiments/transfer.sh guiBlue01 blue passed with recording holds. Final positions (0.224,0.691,0.045) and (0.781,0.656,0.045), stable over final readings. The direct-from-floor limitation for both fixtures remains.
- Regression harnesses saved under ignored build/ (local), from repo root. Use fresh labels on replay. Use one GUI at a time.
```
bash docs/experiments/mazeArm.sh repeatMenuMaze
bash build/negTest.sh repeatMenuGestures
bash build/httpReg.sh repeatMenuPick
GUI=true bash docs/experiments/mission.sh repeatMenuDelivery mission:=true
```
The first three scripts override DDS domain and Classic port for isolated tests. Browser regression sends PCM data to the real local server, tests a duplicate POST and drops a TCP connection. Refresh any previously open webpage after restarting the server. No system package changes, commits or pushes.

## Experimental arm upgrade — 2026-12-20

Branch `experimental/arm-upgrade`, base `762c759`. The manual p. 1 requires three or more independent DOF and 3D manipulation. The original custom reach, cross and lift slides independently span X, Y and Z (630, 240 and 310 mm travel), even excluding the jaws. Keep the recorded original for the maze and staircase delivery.

Opt in with `scara:=true`. The custom RRPR arm uses two 620 mm horizontal links, shoulder and elbow yaw, 340 mm vertical travel and independent wrist yaw plus paired jaws. Analytical IK uses known object coordinates and Gazebo base pose, with a 0.16–1.235 m shoulder radius guard and joint limits. This is a stationary demo with three original XY pickup points, two 45 mm stands and a ball receiver. No object attachment or teleporting. No perception of moved objects. Standalone mode excludes navigation and staircase launches.

Files in me332_go2 include urdf/{arm,scara}.xacro, config/scara.yaml, launch/course.launch.py, scripts/{activate,demo_session,scara}.py and CMakeLists.txt. Also tools/interact.py and docs/experiments/scara.sh. No system dependency changes. Default arm model checked against the original. Stable missions were not rerun.

- scara01–05 debugging included tipping and block ejection. Adjusted opening, support clearance and grip, lifted vertically first and raised the slide end 22 mm to clear the taller objects.
- scara06 passed in GUI-enabled Classic. Three 16 kHz WAV requests were transcribed and executed in one simulation. Peak sampled lifts from `gz model -m NAME -p` were red 155.3 mm, green 127.6 mm and blue 126.7 mm. Final XY positions in metres were (0.733, 0.179), (0.274, 0.651), (0.760, 0.648). All settled at Z ≈ 0.045 m, cylinder upright, ball within the frame. The base drifted about 37 mm. Logs are local. Browser microphone input for the new mode remains a manual check.
- scara07 passed on a fresh GUI launch with target:=all. Red, green and blue rose 162.9, 124.8 and 120.4 mm and settled at (0.700, 0.297), (0.265, 0.664) and (0.758, 0.648) m. Arm folded and base remained upright. Two runs do not establish long-term reliability.

Run from ~/ROS-Project in WSL. Source tools/go2-env.bash in both terminals. Stop previous launches first.

```bash
# Terminal 1
cd ~/ROS-Project
source tools/go2-env.bash
colcon build --symlink-install --packages-select me332_go2
ros2 launch me332_go2 course.launch.py gui:=true scara:=true
# Terminal 2 after scara/hold
cd ~/ROS-Project
source tools/go2-env.bash
ros2 run me332_go2 scara.py --ros-args -p use_sim_time:=true -p target:=all
```

For voice use `python3 tools/interact.py --scara` instead of the last command. Open http://localhost:8765 and click **Speak for 5 seconds** per request. Say “Please pick up the red ball”, then repeat for “green cylinder” and “blue block” after each fold. Use each target once per launch. Restart the simulation to reset objects. Frame all three objects from above and slightly to the side. Confirm pickup, clearance, release and fold visually.

Local experiments used `bash docs/experiments/scara.sh scara06 voice` (cached pick16, scara-green-16 and scara-blue-16 WAVs under build/interaction) and `bash docs/experiments/scara.sh scara07 all`. Use a fresh label for every replay. The harness launches and closes Gazebo, so stop any manual launch first.

## SCARA industrial styling and recording check

Local pre-styling checkpoint `build/scara-before-refinement.tar.gz` verified with tar -d. To inspect a recoverable copy, run `mkdir -p build/scara-reference && tar -xzf build/scara-before-refinement.tar.gz -C build/scara-reference`. The earlier files are under that directory. Keep the archive if cleaning build.

- scripts/build_scara_meshes.py and CMakeLists.txt generate seven original COLLADA meshes at configure time. launch/course.launch.py applies them and frames the SCARA scene only. Four axes plus the jaws. The tapered shells, flanges, guides and open finger frames are visual details. The modeled collision surfaces including solid finger contacts, inertias, joints and controller definitions matched the checkpoint.
- Ran `bash docs/experiments/scara.sh scara08 all` after building. Gazebo sampled peak lifts of 160.8 mm red, 122.7 mm green and 120.7 mm blue. Final XY in metres were (0.610, 0.142), (0.272, 0.656), (0.758, 0.645), respectively, with all centres at Z ≈ 0.045 m. All three transfers passed and the arm folded. The existing stand name warnings appeared at startup. Evidence in scara08.log and scara08.launch.log.
- After the transfer run, adjusted only the SCARA GUI camera and verified the folded arm and three targets in a paused launch. Preview in build/scara-screen.png. Use the two terminal commands above with target:=all. Start recording at scara/hold before sending the command. No new voice or mobile tests.

## Seven-axis SCARA development

The polished RRPR arm has independent shoulder, elbow, vertical slide and wrist yaw joints. Its original launch remains `scara:=true`. Before development I verified `build/scara-polished-4axis.tar.gz` with tar -d. To inspect the backup in a fresh directory use `mkdir -p build/scara-polished-reference && tar -xzf build/scara-polished-4axis.tar.gz -C build/scara-polished-reference`. The original shared pick_ball.py is also available at 762c759.

- Opt in with `seven:=true`. Joint order is shoulder yaw, elbow yaw, forearm extension (0–150 mm), vertical stroke (279 mm), wrist yaw, pitch, roll. Pitch and roll each allow ±0.52 radians. The coupled fingers are excluded from the seven. The theoretical fully extended planar length increases from 1.24 to 1.39 m. This option trades 61 mm of vertical stroke for wrist clearance.
- The analytical solver accounts for the 109 mm offset between intersecting wrist axes and the grasp point. It takes a world pose and extension, converts to trunk coordinates using Gazebo base feedback and solves the positive elbow branch. A numerical kinematics check at 35 and 140 mm extension gave rank six at the same test pose. The extra joint gives a choice of elbow posture. This is a local result, subject to joint and workspace limits.
- Reused the polished mesh generator, gripper, ROS position control, targets, fixtures and transfer sequence. Changes in me332_go2 include launch/course.launch.py, urdf/{arm,scara,scara_wrist}.xacro, config/scara_seven.yaml, scripts/{scara,pick_ball,build_scara_meshes}.py and the local docs/experiments/scara.sh harness.
- Ran `SEVEN=true bash docs/experiments/scara.sh seven01 all` and repeated with unique labels seven02 and seven03. All three lifted and tilted the red ball. The cylinder was ejected during carry. Wrist inertia and damping tuning, closer fingers and smooth 4 ms command scheduling alone did not resolve this. Seven-axis mode now asks the temporary Classic scene for 160 ODE iterations with SOR 1.0. Course source world and payload parameters are preserved.
- PASS in one full GUI run with `SEVEN=true bash docs/experiments/scara.sh seven04 all`. Use a new label for replay. See seven04.log, seven04.launch.log and build/seven04.png. Sampled peak lifts were 164.7 mm red, 126.2 mm green, 137.6 mm blue. Last XY positions in metres were (0.603, 0.227), (0.260, 0.645), (0.754, 0.635). Ball rolled inside its receiver, cylinder remained upright with residual spin, cube settled flat. Base moved about 56 mm and stayed upright. Arm folded after all three. Earlier trials failed, so repeatability of the final tuning remains unmeasured.
- Red loaded pitch and roll stages reached +13.24° and −14.24° in joint feedback. Above the same commanded blue target the rail changed from 35 to 140 mm, shoulder from 78.99° to 67.16° and elbow from −99.05° to −81.84°. Endpoints were commanded to the same tool pose. No continuous Cartesian path accuracy claim.

```bash
# Terminal 1 in WSL
cd ~/ROS-Project
source tools/go2-env.bash
colcon build --symlink-install --packages-select me332_go2
ros2 launch me332_go2 course.launch.py gui:=true seven:=true

# Terminal 2 in WSL
cd ~/ROS-Project
source tools/go2-env.bash
ros2 topic echo /me332/ready --once
# Wait for scara/hold, start recording, then run
ros2 run me332_go2 scara.py --ros-args -p use_sim_time:=true -p target:=all
```

Allow roughly two minutes. To use the polished four-axis fallback, restart with `scara:=true` in place of `seven:=true` and use the same Terminal 2 commands. The new sequence was tested on the stationary three-object scene only.

## Seven-axis full integration — experimental/full-integration

Local 6501cb8 on experimental/arm-upgrade preserves the polished arms. Main stays at 762c759. The journal and logs are local. Code changes cover course.launch.py, activate.py, demo_session.py, scara.py, transfer.py, tools/interact.py and docs/experiments/{mission,scara}.sh. No new dependency. The no-arm, original arm, green/blue fixture and four-axis generated robot descriptions matched 6501cb8. Seven-axis geometry is preserved with position PID control.

- intMaze1 and intSteps1 lost balance using direct position control. The direct ODE solver made intMaze2 and intSteps2 unstable. Kept the iterative solver and used Gazebo position PID for the mobile seven-axis chain. Shoulder −1.16 and wrist +1.16 rad tuck the elbow beside the trunk. Delivery starts in pickup posture, keeps the rail retracted, closes the physical jaws throughout the existing stair gait and recomputes release from fresh base feedback. No model pose writes or attachment.
- intMotion2 passed with recorded wave.mp4 and wave2.mp4. Lower and raise at frames 224 and 480, Gazebo base Z 236.6 → 180.0 → 236.4 mm. The earlier lower.mp4 returned Tracking. Motion probe showed 720 finite lidar ranges, 0.657 m in the walking phase, 0.677 m including stopping, 24.5° settled turn and 3.1 mm drift over 2 s. TF lookups returned.
- intMaze3 passed in headless Classic with the recorded maze16.wav instruction. Five Nav2 successes in 115 s. Final Gazebo XY (−6.01044, −5.77743) m, 0.223 m from the finish. See intMaze3.csv and intMaze3.log. intSteps3 headless passed 3 up and 3 down in 164 s simulated, final (4.079, 0.012, 0.291) m, beyond last edge at 3.60 m.
- intDelivery1 GUI passed. Recorded request.ezDv.wav → scara_mission. Ball started at (0.38, 0.55, 0.045), reached Z 0.507 at X 2.015 m over the crest, peak sampled Z 0.575 m. Three final readings at (4.7793, 0.6151, 0.045), 71 mm from receiver centre. Final Go2 X 4.111 m, arm folded. One pass per successful configuration. Browser live microphone and webcam remain a manual check.
- intVoice1 recognized and placed all three objects. Base pitch made the final clear command exceed the quill limit. Changed workcell retraction to vertical motion within available travel. intVoice2 timed out on an initial Gazebo pose query before speech. intVoice3 ended with a Gazebo shared pointer assertion during the blue carry. The seven-axis workcell now uses the same joint servos as the mobile configurations.
- intVoice4 timed out reading the initial paused pose. intVoice5 placed red and green but the wrist deflected during blue lowering. intVoice6 passed all three releases with 25 mm extra blue clearance (sampled lifts 160, 128 and 123 mm), then missed final shoulder home by 0.022 rad after base drift. Switched the workcell parking angles to shoulder +0.30 and wrist −0.30 rad for wall clearance. intVoice7 commanded the parking pose too early on startup. The next run holds the measured home through the initial simulation clock update.

- intVoice8 GUI passed red and green voice transfers with lifts 161.1 mm and 134.2 mm, both released and folded. The third request lifted blue 127 mm and transported it, but jaw opening hit a tracking error. Base X had drifted about 61 mm. intBlue1 GUI on a fresh launch passed the recorded blue request, lifted 127.8 mm, released flat at (0.71954, 0.63392, 0.045) m, 8.9 mm from target, folded with 0.00080 maximum joint error. Three consecutive transfers remain unreliable. Record red then green, restart Gazebo before blue. Earlier technical logs and all local artifacts preserved.

### GUI replay

Start from fresh WSL terminals. In each run `cd ~/ROS-Project` then `source tools/go2-env.bash`. Build once with `colcon build --symlink-install --packages-select me332_go2`. Stop the old launch and interaction server with Ctrl+C and wait for shutdown between scenes. Wait for Go2 controllers active or `ros2 topic echo /me332/ready --once`. Keep automatic holds paused until the matching task starts.

```bash
# Each pair is launch in terminal 1, then action in terminal 2.
ros2 launch me332_go2 course.launch.py gui:=true seven:=true mobile:=true
python3 docs/experiments/motion.py

# Same launch, fresh scene for gestures
python3 tools/interact.py

ros2 launch me332_go2 course.launch.py gui:=true seven:=true navigation:=true
ros2 lifecycle get /bt_navigator   # wait for active
python3 tools/interact.py --wav build/interaction/maze16.wav

ros2 launch me332_go2 course.launch.py gui:=true seven:=true
python3 tools/interact.py --scara

ros2 launch me332_go2 course.launch.py gui:=true seven:=true crawl:=true
ros2 run me332_go2 crawl.py --ros-args -p use_sim_time:=true

ros2 launch me332_go2 course.launch.py gui:=true seven:=true mission:=true
python3 tools/interact.py --scara --wav build/interaction/request.ezDv.wav
```

Browser at http://localhost:8765. Use Show gesture, lower or raise one visible palm per capture. For voice use Speak for 5 seconds. Use the server with --scara for pickup and delivery. Say “Please pick up the red ball”, then “Please pick up the green cylinder” after folding. Restart the workcell and say “Please pick up the blue block” first on the fresh launch. In the mission say “Please carry the red ball over the staircase”. For maze speech use plain python3 tools/interact.py and say “Please guide me through the maze to the finish”. For direct replay use ros2 run me332_go2 maze.py or ros2 run me332_go2 scara.py --ros-args -p use_sim_time:=true -p target:=mission in the corresponding scene. Four-axis fallback uses scara:=true alone. Original prismatic launch commands are above.

### Exact local regression invocations

From the repository root in Bash with a fresh log label each time. Headless runs for maze, empty stairs and gestures, GUI for delivery and workcell. The sed filters only adapt existing harness arguments for their isolated domains.

```bash
sed 's/navigation:=true arm:=true gui:=true/navigation:=true seven:=true gui:=false/' docs/experiments/mazeArm.sh | bash -s -- intMaze3
sed '/^source tools/a export ROS_DOMAIN_ID=74 GAZEBO_MASTER_URI=http://127.0.0.1:11374' docs/experiments/crawl.sh | GUI=false bash -s -- intSteps3 crawl:=true seven:=true
sed '/^source tools/a export ROS_DOMAIN_ID=75 GAZEBO_MASTER_URI=http://127.0.0.1:11375' docs/experiments/mission.sh | GUI=true bash -s -- intDelivery1 mission:=true seven:=true
sed '/^source tools/a export ROS_DOMAIN_ID=77 GAZEBO_MASTER_URI=http://127.0.0.1:11377' docs/experiments/scara.sh | SEVEN=true bash -s -- intVoice4 voice
SEVEN=true bash docs/experiments/scara.sh intVoice8 voice
sed 's/for clip in pick16 scara-green-16 scara-blue-16/for clip in scara-blue-16/' docs/experiments/scara.sh | SEVEN=true bash -s -- intBlue1 voice
# With the mobile launch in another shell, replay inputs in order
python3 tools/interact.py --video build/interaction/wave.mp4
python3 tools/interact.py --video build/interaction/wave2.mp4
python3 docs/experiments/motion.py
```
