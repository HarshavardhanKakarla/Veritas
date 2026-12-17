import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    bringup_pkg = get_package_share_directory('wh_auditor_bringup')
    nav_pkg = get_package_share_directory('wh_auditor_nav')
    backend_url = os.environ.get('BACKEND_URL', 'http://localhost:8000')

    return LaunchDescription([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(bringup_pkg, 'launch', 'sim.launch.py'))
        ),
        Node(
            package='robot_localization',
            executable='ekf_node',
            parameters=[os.path.join(nav_pkg, 'config', 'ekf.yaml'), {'use_sim_time': True}],
        ),
        Node(
            package='wh_auditor_nav',
            executable='warehouse_nav_manager',
            parameters=[{'backend_url': backend_url, 'use_sim_time': True}],
        ),
        Node(
            package='wh_auditor_perception',
            executable='inventory_scanner_node',
            parameters=[{'use_sim_time': True}],
        ),
        Node(
            package='wh_auditor_perception',
            executable='product_recognition_node',
            parameters=[{'use_sim_time': True}],
        ),
        Node(
            package='wh_auditor_audit',
            executable='audit_engine_node',
            parameters=[{'use_sim_time': True}],
        ),
        Node(
            package='wh_auditor_audit',
            executable='db_sync_node',
            parameters=[{'backend_url': backend_url, 'use_sim_time': True}],
        ),
        Node(
            package='wh_auditor_audit',
            executable='dashboard_bridge_node',
            parameters=[{'backend_url': backend_url, 'use_sim_time': True}],
        ),
    ])

