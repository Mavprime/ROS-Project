"""Run SLAM and Nav2 against the live Go2 course session."""
from ament_index_python.packages import get_package_share_path
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from nav2_common.launch import RewrittenYaml


def generate_launch_description():
    baseline = get_package_share_path('robot_nav')
    nav = get_package_share_path('nav2_bringup')
    params = RewrittenYaml(
        source_file=str(baseline / 'config/nav2_params.yaml'),
        param_rewrites={
            'robot_base_frame': 'base_footprint',
            'robot_radius': '0.32',
            'inflation_radius': '0.45',
            'max_vel_theta': '0.45',
            'max_vel_x': '0.20',
            'max_speed_xy': '0.20',
            # CHAMP stalls on very small DWB terminal translation samples.
            'min_speed_xy': '0.095',
            'min_speed_theta': '0.20',
            'trans_stopped_velocity': '0.06',
            'xy_goal_tolerance': '0.16',
            'yaw_goal_tolerance': '0.20',
            'required_movement_radius': '0.17',
            'movement_time_allowance': '20.0',
            'max_rotational_vel': '0.45',
            'min_rotational_vel': '0.2',
        }, convert_types=True)
    return LaunchDescription([
        IncludeLaunchDescription(PythonLaunchDescriptionSource(
            str(baseline / 'launch/slam.launch.py'))),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(
            str(nav / 'launch/navigation_launch.py')),
            launch_arguments={'use_sim_time': 'true', 'autostart': 'true',
                              'params_file': params}.items()),
    ])
