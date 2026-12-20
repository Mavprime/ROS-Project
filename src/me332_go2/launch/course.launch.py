import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, RegisterEventHandler, OpaqueFunction
from launch.conditions import IfCondition
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def description(arm):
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
    if arm:
        control = robot.find(".//plugin[@name='gazebo_ros2_control']")
        ET.SubElement(control, 'parameters').text = str(
            get_package_share_path('me332_go2') / 'config/arm.yaml')
    laser = robot.find("joint[@name='laser_joint']/origin")
    return ET.tostring(robot, encoding='unicode'), float(laser.get('xyz').split()[2])


def launch_course(context):
    arm = IfCondition(LaunchConfiguration('arm')).evaluate(context)
    model, laser_height = description(arm)
    controllers = ['joint_states_controller', 'joint_group_effort_controller']
    if arm:
        controllers.append('arm_controller')
    world = get_package_share_path('robot_nav') / 'worlds/me332_final_project_classic.world'
    gait = {}
    if IfCondition(LaunchConfiguration('stairs')).evaluate(context):
        world = get_package_share_path('me332_go2') / 'worlds/stairs.world'
        gait = {'gait.swing_height': 0.15, 'gait.nominal_height': 0.29,
                'gait.stance_duration': 0.62, 'gait.com_x_translation': 0.025}
    config = get_package_share_path('go2_config') / 'config'
    clock = {'use_sim_time': True}
    spawner = Node(
        package='controller_manager', executable='spawner', output='screen',
        arguments=controllers + ['--inactive'])

    # Gazebo must advance to complete the controller switch. Wait for all
    # controllers to be configured before releasing the robot.
    def start_physics(event, context):
        if event.returncode:
            raise RuntimeError('Go2 controller setup failed')
        return [Node(package='me332_go2', executable='activate.py', output='screen',
                     parameters=[{'controllers': controllers}])]

    return [
        ExecuteProcess(cmd=['gzserver', '-u', '-s', 'libgazebo_ros_init.so',
                            '-s', 'libgazebo_ros_factory.so', str(world), '--ros-args',
                            '--params-file', str(get_package_share_path('me332_go2') / 'urdf/clock.yaml')], output='screen'),
        ExecuteProcess(cmd=['gzclient'], condition=IfCondition(LaunchConfiguration('gui'))),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[clock, {'robot_description': model}]),
        Node(package='gazebo_ros', executable='spawn_entity.py', output='screen',
             arguments=['-entity', 'go2', '-topic', 'robot_description',
                        '-z', '0.27', '-Y', LaunchConfiguration('heading')]),
        Node(package='champ_base', executable='quadruped_controller_node',
             parameters=[clock, {
                 'urdf': model, 'publish_joint_states': False,
                 # CHAMP exposes predicted stance contacts in this mode.
                 # Joint feedback still comes exclusively from ros2_control.
                 'gazebo': False, 'publish_foot_contacts': True,
                 'publish_joint_control': True,
                 'joint_controller_topic': 'joint_group_effort_controller/joint_trajectory',
             }, str(config / 'joints/joints.yaml'), str(config / 'links/links.yaml'),
                 str(config / 'gait/gait.yaml'), gait],
             remappings=[('cmd_vel/smooth', 'cmd_vel')]),
        Node(package='me332_go2', executable='leg_odometry.py',
             parameters=[clock, {'laser_height': laser_height}]),
        RegisterEventHandler(OnProcessExit(target_action=spawner,
                                         on_exit=start_physics)),
        spawner,
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('stairs', default_value='false'),
        DeclareLaunchArgument('gui', default_value='false'),
        DeclareLaunchArgument('arm', default_value='false'),
        DeclareLaunchArgument('heading', default_value='-1.57079633'),
        OpaqueFunction(function=launch_course),
    ])
