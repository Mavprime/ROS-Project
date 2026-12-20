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


def description(arm, fixture):
    source = get_package_share_path('me332_go2') / 'urdf/course.xacro'
    robot = ET.fromstring(xacro.process_file(str(source), mappings={"arm": str(arm).lower()}).toxml())
    # Use one GazeboSystem for all legs so hold_joints is declared once.
    system, *others = robot.findall('ros2_control')
    system.set('name', 'go2')
    for other in others:
        system.extend(other.findall('joint'))
        robot.remove(other)
    stance = {'hip': 0.0, 'upper_leg': 1.02, 'lower_leg': -2.03}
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
    if arm and fixture != 'none':
        # Lower the supporting shelves for the flat bottoms. A diagonally
        # approached 90 mm cube needs clearance for its 127 mm diagonal.
        cube = fixture == 'blue'
        for side, sign in (('left_jaw', 1), ('right_jaw', -1)):
            lip = robot.find("joint[@name='%s_lip_joint']/origin" % side)
            lip.set('xyz', f'0 {-sign*.015} -0.062')
            if cube:
                robot.find("joint[@name='%s_joint']/origin" % side).set(
                    'xyz', f'0 {sign*.107} -0.065')
            jaw = robot.find("link[@name='%s']" % side)
            for part in ('visual','collision'):
                jaw.find(part+'/origin').set('xyz','0 0 0')
                jaw.find(part+'/geometry/box').set('size','0.135 0.008 0.124')
        if cube:
            palm = robot.find("link[@name='palm']")
            for part in list(palm):
                if part.tag in ('collision','visual') and part.find('origin') is not None:
                    x = float(part.find('origin').get('xyz').split()[0])
                    part.find('origin').set('xyz',f'{.080 if x>0 else -.080} 0 -0.04')
    if arm:
        control = robot.find(".//plugin[@name='gazebo_ros2_control']")
        ET.SubElement(control, 'parameters').text = str(
            get_package_share_path('me332_go2') / 'config/arm.yaml')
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
    if mission:
        mode = 'mission'
    elif crawl:
        mode = 'crawl'
    elif IfCondition(LaunchConfiguration('stairs')).evaluate(context):
        mode = 'stairs'
    elif fixture != 'none':
        mode = fixture
    elif arm and abs(heading-.30) < .13:
        mode = 'red'
    else:
        mode = 'course'
    if navigation and mode != 'course':
        raise ValueError('Use navigation:=true with the default course heading and world.')
    model, laser_height = description(arm, fixture)
    controllers = ['joint_states_controller', 'joint_group_effort_controller']
    if arm:
        controllers.append('arm_controller')
    world = get_package_share_path('robot_nav') / 'worlds/me332_final_project_classic.world'
    if fixture != 'none':
        if crawl or IfCondition(LaunchConfiguration('stairs')).evaluate(context) or not arm:
            raise ValueError('Use fixture with arm:=true in the official course only')
        layout = ET.parse(world)
        name = {'green':'target_green_cyl','blue':'target_blue_cube'}[fixture]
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
        folder = TemporaryDirectory(prefix="me332-fixture-")
        atexit.register(folder.cleanup)
        world = Path(folder.name) / f'{fixture}.world'
        layout.write(world)
    gait = {}
    if crawl or IfCondition(LaunchConfiguration('stairs')).evaluate(context):
        world = get_package_share_path('me332_go2') / 'worlds/stairs.world'
        gait = {'gait.swing_height': 0.15, 'gait.nominal_height': 0.29,
                'gait.stance_duration': 0.62, 'gait.com_x_translation': 0.025}
    config = get_package_share_path('go2_config') / 'config'
    clock = {'use_sim_time': True}
    spawner = Node(
        package='controller_manager', executable='spawner', output='screen',
        arguments=controllers + ['--inactive', '--controller-manager-timeout', '25'])

    spawn = Node(package='gazebo_ros', executable='spawn_entity.py', output='screen',
             arguments=['-entity', 'go2', '-topic', 'robot_description',
                        '-x', '-0.06' if mission else '0', '-y', '0.55' if mission else '0',
                        '-z', '0.27', '-Y', '0.0' if crawl else LaunchConfiguration('heading')])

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

    return [
        ExecuteProcess(cmd=['gzserver', '-u', '-s', 'libgazebo_ros_init.so',
                            '-s', 'libgazebo_ros_factory.so', str(world), '--ros-args',
                            '--params-file', str(get_package_share_path('me332_go2') / 'urdf/clock.yaml')], output='screen'),
        ExecuteProcess(cmd=['gzclient'], condition=IfCondition(LaunchConfiguration('gui'))),
        Node(package='gazebo_ros', executable='spawn_entity.py', output='screen',
             condition=None if mission else IfCondition(LaunchConfiguration('tray')),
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
