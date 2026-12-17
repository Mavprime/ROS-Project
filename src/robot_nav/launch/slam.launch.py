import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    # 获取 robot_nav 包的共享目录路径
    pkg_share = get_package_share_directory('robot_nav')
    
    # 定位到你的 SLAM 参数文件
    slam_params_file = os.path.join(pkg_share, 'config', 'mapper_params_online_async.yaml')

    return LaunchDescription([
        Node(
            package='slam_toolbox',
            executable='async_slam_toolbox_node',
            name='slam_toolbox',
            output='screen',
            # 关键：必须显式传入 use_sim_time 为 True
            parameters=[slam_params_file, {'use_sim_time': True}]
        )
    ])
