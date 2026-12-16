"""Start Gazebo Harmonic with the maze, the ROS-Gazebo bridge, and both nodes.

  ros2 launch maze_voice maze_voice.launch.py
  ros2 launch maze_voice maze_voice.launch.py engine:=vosk vosk_model:=/path/to/vosk-model-small-en-us-0.15
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    share = get_package_share_directory("maze_voice")
    world = os.path.join(share, "worlds", "maze.sdf")
    bridge = os.path.join(share, "config", "bridge.yaml")
    gz = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory("ros_gz_sim"), "launch", "gz_sim.launch.py")),
        launch_arguments={"gz_args": f"-r {world}"}.items(),
    )
    return LaunchDescription([
        DeclareLaunchArgument("engine", default_value="pocketsphinx"),
        DeclareLaunchArgument("vosk_model", default_value=""),
        gz,
        Node(package="ros_gz_bridge", executable="parameter_bridge",
             parameters=[{"config_file": bridge, "use_sim_time": True}], output="screen"),
        Node(package="maze_voice", executable="voice_node", output="screen",
             parameters=[{"engine": LaunchConfiguration("engine"),
                          "vosk_model": LaunchConfiguration("vosk_model")}]),
        Node(package="maze_voice", executable="command_node", output="screen",
             parameters=[{"use_sim_time": True}]),
    ])
