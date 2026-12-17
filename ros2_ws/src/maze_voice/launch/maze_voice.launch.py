"""Start Gazebo Harmonic with the maze, the ROS-Gazebo bridge, and both nodes.

  ros2 launch maze_voice maze_voice.launch.py
  ros2 launch maze_voice maze_voice.launch.py engine:=vosk vosk_model:=/path/to/vosk-model-small-en-us-0.15
  ros2 launch maze_voice maze_voice.launch.py headless:=true wav_inbox:=/tmp/inbox

headless:=true runs the Gazebo server only (no window), with the GPU lidar rendered off-screen.
wav_inbox:=DIR makes the voice node transcribe WAV files dropped in DIR instead of the microphone
(tools/gazebo_run.py uses this for the recorded Gazebo run).
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def gazebo(context):
    world = os.path.join(get_package_share_directory("maze_voice"), "worlds", "maze.sdf")
    headless = LaunchConfiguration("headless").perform(context).lower() in ("1", "true", "yes")
    args = f"-s -r --headless-rendering {world}" if headless else f"-r {world}"
    return [IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory("ros_gz_sim"), "launch", "gz_sim.launch.py")),
        launch_arguments={"gz_args": args}.items(),
    )]


def generate_launch_description():
    share = get_package_share_directory("maze_voice")
    bridge = os.path.join(share, "config", "bridge.yaml")
    return LaunchDescription([
        DeclareLaunchArgument("engine", default_value="pocketsphinx"),
        DeclareLaunchArgument("vosk_model", default_value=""),
        DeclareLaunchArgument("headless", default_value="false"),
        DeclareLaunchArgument("wav_inbox", default_value=""),
        OpaqueFunction(function=gazebo),
        Node(package="ros_gz_bridge", executable="parameter_bridge",
             parameters=[{"config_file": bridge, "use_sim_time": True}], output="screen"),
        Node(package="maze_voice", executable="voice_node", output="screen",
             parameters=[{"engine": LaunchConfiguration("engine"),
                          "vosk_model": LaunchConfiguration("vosk_model"),
                          "wav_inbox": LaunchConfiguration("wav_inbox")}]),
        Node(package="maze_voice", executable="command_node", output="screen",
             parameters=[{"use_sim_time": True}]),
    ])
