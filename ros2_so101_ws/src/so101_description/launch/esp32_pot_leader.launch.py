import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    package_share = FindPackageShare("so101_description")
    package_path = get_package_share_directory("so101_description")
    rviz_config = PathJoinSubstitution([package_share, "rviz", "so101.rviz"])
    urdf_path = os.path.join(package_path, "urdf", "so101_6dof_rviz.urdf")

    bind_ip = DeclareLaunchArgument("bind_ip", default_value="0.0.0.0")
    bind_port = DeclareLaunchArgument("bind_port", default_value="50103")
    stale_timeout = DeclareLaunchArgument("stale_timeout", default_value="1.0")

    with open(urdf_path, encoding="utf-8") as urdf_file:
        robot_description = {"robot_description": urdf_file.read()}

    return LaunchDescription(
        [
            bind_ip,
            bind_port,
            stale_timeout,
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                parameters=[robot_description],
                output="screen",
            ),
            Node(
                package="so101_description",
                executable="esp32_pot_leader_udp_receiver.py",
                parameters=[
                    {
                        "bind_ip": LaunchConfiguration("bind_ip"),
                        "bind_port": ParameterValue(LaunchConfiguration("bind_port"), value_type=int),
                        "stale_timeout": ParameterValue(
                            LaunchConfiguration("stale_timeout"), value_type=float
                        ),
                    }
                ],
                output="screen",
            ),
            Node(
                package="rviz2",
                executable="rviz2",
                arguments=["-d", rviz_config],
                output="screen",
            ),
        ]
    )
