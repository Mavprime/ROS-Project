import xml.etree.ElementTree as ET
import atexit
import os
import socket
from urllib.parse import urlparse
from tempfile import TemporaryDirectory
from pathlib import Path

from ament_index_python.packages import get_package_share_path
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, RegisterEventHandler,
                            IncludeLaunchDescription, OpaqueFunction)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def scara_visuals(robot):
    """Replace primitive visuals only, after applying the fixture dimensions."""
    folder = get_package_share_path('me332_go2') / 'scara_meshes'
    parts = {name: name for name in ('shoulder', 'elbow', 'quill', 'lift', 'palm')}
    if robot.find("link[@name='extension']") is not None:
        parts.update(elbow='sleeve', extension='extension', quill='long_quill',
                     yaw_mount='yaw_mount', pitch='pitch', lift='flange')
    for side in ('left_jaw', 'right_jaw'):
        parts[side] = 'finger'
        parts[side + '_lip'] = 'shoe'
    for name, mesh in parts.items():
        link = robot.find(f"link[@name='{name}']")
        for visual in link.findall('visual'):
            link.remove(visual)
        geometry = ET.SubElement(ET.SubElement(link, 'visual'), 'geometry')
        ET.SubElement(geometry, 'mesh', filename=(folder / (mesh + '.dae')).as_uri())
        # Let Gazebo render each embedded finish instead of tinting the whole link.
        for extension in robot.findall(f"gazebo[@reference='{name}']"):
            for material in extension.findall('material'):
                extension.remove(material)
            if not len(extension):
                robot.remove(extension)


def description(arm, fixture, scara=False, seven=False, transport=False):
    source = get_package_share_path('me332_go2') / 'urdf/course.xacro'
    robot = ET.fromstring(xacro.process_file(str(source), mappings={
        "arm": str(arm).lower(), "scara": str(scara).lower(),
        "seven": str(seven).lower()}).toxml())
    # Use one GazeboSystem for all legs so hold_joints is declared once.
    system, *others = robot.findall('ros2_control')
    system.set('name', 'go2')
    for other in others:
        system.extend(other.findall('joint'))
        robot.remove(other)
    stance = {'hip': 0.0, 'upper_leg': 1.02, 'lower_leg': -2.03}
    if transport:
        # Fold diagonally alongside the trunk. Keep the gripper facing forward.
        for name, value in [('shoulder', -1.16), ('wrist', 1.16)]:
            joint = system.find(f"joint[@name='{name}_joint']")
            joint.find("state_interface[@name='position']/param[@name='initial_value']").text = str(value)
    if seven:
        # Apply joint torques through Gazebo's built-in position servo. Direct
        # position writes on this long chain can destabilize the contact solver.
        gains = {'shoulder': (120, 3), 'elbow': (90, 2.1), 'extension': (1800, 20),
                 'quill': (2000, 16), 'wrist': (4, .04), 'pitch': (7, .06),
                 'roll': (7, .06), 'left_jaw': (1000, 3), 'right_jaw': (1000, 3)}
        for name, (kp, kd) in gains.items():
            joint = system.find(f"joint[@name='{name}_joint']")
            joint.find('command_interface').set('name', 'position_pid')
            for key, value in [('pos_kp', kp), ('pos_ki', 0), ('pos_kd', kd)]:
                ET.SubElement(joint, 'param', name=key).text = str(value)
    for joint in system.findall('joint'):
        if joint.find("command_interface[@name='effort']") is None:
            continue
        kind = joint.get('name')[3:-6]
        position = joint.find("state_interface[@name='position']")
        value = position.find("param[@name='initial_value']")
        if value is None:
            value = ET.SubElement(position, 'param', name='initial_value')
        value.text = str(stance[kind])
    # Keep the reference stream separate from the estimator.
    robot.find(".//plugin[@name='p3d_base_controller']/gaussian_noise").text = '0'
    if arm and (fixture != 'none' or scara):
        # Lower the supporting shelves for the flat bottoms. A diagonally
        # approached 90 mm cube needs clearance for its 127 mm diagonal.
        cube = fixture == 'blue'
        for side, sign in (('left_jaw', 1), ('right_jaw', -1)):
            lip = robot.find("joint[@name='%s_lip_joint']/origin" % side)
            lip.set('xyz', f'0 {-sign*.015} -0.062')
            if scara:
                robot.find("joint[@name='%s_joint']/limit" % side).set('lower', '-0.019')
            if cube:
                robot.find("joint[@name='%s_joint']/origin" % side).set(
                    'xyz', f'0 {sign*.107} -0.065')
            jaw = robot.find("link[@name='%s']" % side)
            for part in ('visual','collision'):
                jaw.find(part+'/origin').set('xyz','0 0 0')
                jaw.find(part+'/geometry/box').set('size','0.135 0.008 0.124')
        if cube or scara:
            palm = robot.find("link[@name='palm']")
            for part in list(palm):
                if part.tag in ('collision','visual') and part.find('origin') is not None:
                    x = float(part.find('origin').get('xyz').split()[0])
                    part.find('origin').set('xyz',f'{.080 if x>0 else -.080} 0 -0.04')
    if scara:
        scara_visuals(robot)
    if arm:
        control = robot.find(".//plugin[@name='gazebo_ros2_control']")
        config = 'scara.yaml' if scara else 'arm.yaml'
        if seven:
            config = 'scara_seven.yaml'
        ET.SubElement(control, 'parameters').text = str(
            get_package_share_path('me332_go2') / 'config' / config)
    laser = robot.find("joint[@name='laser_joint']/origin")
    return ET.tostring(robot, encoding='unicode'), float(laser.get('xyz').split()[2])


def launch_course(context):
    master = urlparse(os.environ.get('GAZEBO_MASTER_URI', 'http://127.0.0.1:11345'))
    with socket.socket() as check:
        check.settimeout(.4)
        if check.connect_ex((master.hostname, master.port)) == 0:
            raise RuntimeError('Gazebo master already running. Stop the previous course launch '
                               'with Ctrl+C and wait for it to exit before starting another.')
    mission = IfCondition(LaunchConfiguration('mission')).evaluate(context)
    crawl = mission or IfCondition(LaunchConfiguration('crawl')).evaluate(context)
    arm = mission or IfCondition(LaunchConfiguration('arm')).evaluate(context)
    fixture = LaunchConfiguration('fixture').perform(context)
    heading = float(LaunchConfiguration('heading').perform(context))
    navigation = IfCondition(LaunchConfiguration('navigation')).evaluate(context)
    seven = IfCondition(LaunchConfiguration('seven')).evaluate(context)
    mobile = IfCondition(LaunchConfiguration('mobile')).evaluate(context)
    stairs = crawl or IfCondition(LaunchConfiguration('stairs')).evaluate(context)
    scara = seven or IfCondition(LaunchConfiguration('scara')).evaluate(context)
    if mobile and not seven:
        raise ValueError('Use mobile:=true with seven:=true')
    if scara and (fixture != 'none' or (not seven and (navigation or stairs))):
        raise ValueError('SCARA uses its own fixtures. Mobile modes require seven:=true.')
    workcell = scara and not (mobile or navigation or stairs)
    arm = arm or scara
    if workcell:
        mode = 'scara'
    elif mission:
        mode = 'seven_mission' if seven else 'mission'
    elif crawl:
        mode = 'crawl'
    elif IfCondition(LaunchConfiguration('stairs')).evaluate(context):
        mode = 'stairs'
    elif fixture != 'none':
        mode = fixture
    elif arm and not seven and abs(heading-.30) < .13:
        mode = 'red'
    else:
        mode = 'course'
    if navigation and mode != 'course':
        raise ValueError('Use navigation:=true with the default course heading and world.')
    model, laser_height = description(arm, fixture, scara, seven,
                                      transport=seven and not (workcell or mission))
    controllers = ['joint_states_controller', 'joint_group_effort_controller']
    if arm:
        controllers.append('arm_controller')
    world = get_package_share_path('robot_nav') / 'worlds/me332_final_project_classic.world'
    gait = {}
    if stairs:
        world = get_package_share_path('me332_go2') / 'worlds/stairs.world'
        gait = {'gait.swing_height': 0.15, 'gait.nominal_height': 0.29,
                'gait.stance_duration': 0.62, 'gait.com_x_translation': 0.025}
    layout = None
    if seven or workcell or fixture != 'none':
        layout = ET.parse(world)
    if workcell or fixture != 'none':
        if stairs or not arm:
            raise ValueError('Use fixture with arm:=true in the official course only')
        name = 'target_green_cyl' if scara else {'green':'target_green_cyl','blue':'target_blue_cube'}[fixture]
        pose = layout.find(f"world/model[@name='{name}']/pose")
        xyz = pose.text.split()
        xyz[2] = '0.090'
        pose.text = ' '.join(xyz)
        # A passive stand. The original dynamic body, mass and contacts are unchanged.
        layout.find('world').append(ET.fromstring(f'''
          <model name="pickup_stand">
            <static>true</static><pose>{xyz[0]} {xyz[1]} 0.0225 0 0 0</pose>
            <link name="post">
              <collision name="base"><geometry><cylinder><radius>0.014</radius><length>0.045</length></cylinder></geometry></collision>
              <visual name="base"><geometry><cylinder><radius>0.014</radius><length>0.045</length></cylinder></geometry></visual>
            </link>
          </model>'''))
        if scara:
            from copy import deepcopy
            # Frame the folded elbow and all three pickup points in the demo.
            layout.find('world/gui/camera/pose').text = '-0.36 0.21 2.75 0 1.244 0'
            stand = deepcopy(layout.find("world/model[@name='pickup_stand']"))
            stand.set('name', 'cube_stand')
            block = layout.find("world/model[@name='target_blue_cube']/pose")
            stand.find('.//collision/geometry/cylinder/radius').text = '0.012'
            stand.find('.//visual/geometry/cylinder/radius').text = '0.012'
            coords = block.text.split()
            coords[2] = '0.090'
            block.text = ' '.join(coords)
            stand.find('pose').text = f'{coords[0]} {coords[1]} 0.0225 0 0 0'
            layout.find('world').append(stand)
    if seven:
        # Resolve the extra wrist constraints and light payload contacts together.
        ode = ET.SubElement(layout.find('world/physics'), 'ode')
        solver = ET.SubElement(ode, 'solver')
        ET.SubElement(solver, 'type').text = 'quick'
        ET.SubElement(solver, 'iters').text = '160'
        ET.SubElement(solver, 'sor').text = '1.0'
    if layout is not None:
        folder = TemporaryDirectory(prefix="me332-fixture-")
        atexit.register(folder.cleanup)
        world = Path(folder.name) / f'{fixture}.world'
        layout.write(world)
    config = get_package_share_path('go2_config') / 'config'
    clock = {'use_sim_time': True}
    spawner = Node(
        package='controller_manager', executable='spawner', output='screen',
        arguments=controllers + ['--inactive', '--controller-manager-timeout', '25'])

    spawn = Node(package='gazebo_ros', executable='spawn_entity.py', output='screen',
             arguments=['-entity', 'go2', '-topic', 'robot_description',
                        '-x', '-0.06' if mission else '0', '-y', '0.55' if mission else '0',
                        '-z', '0.27', '-Y', '0.25' if workcell else ('0.0' if crawl else LaunchConfiguration('heading'))])

    def after_spawn(event, context):
        if context.is_shutdown:
            return []
        if event.returncode:
            raise RuntimeError('Go2 did not spawn. Check /spawn_entity and source tools/go2-env.bash.')
        return [spawner]

    # Gazebo must advance to complete the controller switch. Wait for all
    # controllers to be configured before releasing the robot.
    def start_physics(event, context):
        if context.is_shutdown:
            return []
        if event.returncode:
            raise RuntimeError('Go2 controller setup failed')
        actions = [Node(package='me332_go2', executable='activate.py', output='screen',
                     parameters=[{'controllers': controllers, 'mode': mode,
                                  'hold': IfCondition(LaunchConfiguration('gui')).evaluate(context)}])]
        if navigation:
            actions.append(IncludeLaunchDescription(PythonLaunchDescriptionSource(
                str(get_package_share_path('me332_go2') / 'launch/navigation.launch.py'))))
        return actions

    # WSLg audio discovery can block OpenAL past the 30 s spawn timeout.
    gazebo_env = {'ALSOFT_DRIVERS': os.environ.get('ALSOFT_DRIVERS', 'null')}
    return [
        ExecuteProcess(cmd=['gzserver', '-u', '-s', 'libgazebo_ros_init.so',
                            '-s', 'libgazebo_ros_factory.so', str(world), '--ros-args',
                            '--params-file', str(get_package_share_path('me332_go2') / 'urdf/clock.yaml')],
                       additional_env=gazebo_env, output='screen'),
        ExecuteProcess(cmd=['gzclient'], additional_env=gazebo_env,
                       condition=IfCondition(LaunchConfiguration('gui'))),
        Node(package='gazebo_ros', executable='spawn_entity.py', output='screen',
             condition=None if mission or workcell else IfCondition(LaunchConfiguration('tray')),
             arguments=['-entity', 'receiving_frame', '-file',
                        str(get_package_share_path('me332_go2') / 'worlds/receiver.sdf'),
                        '-x', '4.75' if mission else '0.655', '-y', '0.55' if mission else '0.22',
                        '-Y', '0' if mission else '0.25']),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[clock, {'robot_description': model}]),
        RegisterEventHandler(OnProcessExit(target_action=spawn, on_exit=after_spawn)),
        spawn,
        Node(package='champ_base', executable='quadruped_controller_node',
             parameters=[clock, {
                 'urdf': model, 'publish_joint_states': False,
                 # CHAMP exposes predicted stance contacts in this mode.
                 # Joint feedback still comes exclusively from ros2_control.
                 'gazebo': False, 'publish_foot_contacts': True,
                 'publish_joint_control': not crawl,
                 'joint_controller_topic': 'joint_group_effort_controller/joint_trajectory',
             }, str(config / 'joints/joints.yaml'), str(config / 'links/links.yaml'),
                 str(config / 'gait/gait.yaml'), gait],
             remappings=[('cmd_vel/smooth', 'cmd_vel')]),
        Node(package='me332_go2', executable='leg_odometry.py',
             parameters=[clock, {'laser_height': laser_height}]),
        RegisterEventHandler(OnProcessExit(target_action=spawner,
                                         on_exit=start_physics)),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('navigation', default_value='false'),
        DeclareLaunchArgument('scara', default_value='false'),
        DeclareLaunchArgument('seven', default_value='false', description='SCARA with telescopic reach and three-axis wrist'),
        DeclareLaunchArgument('mobile', default_value='false', description='Fold the seven-axis arm for CHAMP locomotion'),
        DeclareLaunchArgument('mission', default_value='false'),
        DeclareLaunchArgument('tray', default_value='false'),
        DeclareLaunchArgument('fixture', default_value='none', choices=['none','green','blue']),
        DeclareLaunchArgument('crawl', default_value='false'),
        DeclareLaunchArgument('stairs', default_value='false'),
        DeclareLaunchArgument('gui', default_value='false'),
        DeclareLaunchArgument('arm', default_value='false'),
        DeclareLaunchArgument('heading', default_value='-1.57079633'),
        OpaqueFunction(function=launch_course),
    ])
