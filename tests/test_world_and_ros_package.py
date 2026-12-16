"""Checks that can be made on the ROS 2 package without ROS installed."""
import ast
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

from maze_voice.maze import Maze

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "ros2_ws", "src", "maze_voice")


def test_world_file_is_up_to_date():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_world.py"), "--check"])
    assert r.returncode == 0


def test_world_is_valid_sdf_with_robot_at_start():
    root = ET.parse(os.path.join(PKG, "worlds", "maze.sdf")).getroot()
    assert root.tag == "sdf"
    models = {m.get("name"): m for m in root.iter("model")}
    assert {"ground", "maze_walls", "maze_bot", "goal_marker"} <= set(models)
    x, y = (float(v) for v in models["maze_bot"].find("pose").text.split()[:2])
    assert Maze().cell_of(x, y) == Maze().start
    plugins = [p.get("filename") for p in root.iter("plugin")]
    assert "gz-sim-diff-drive-system" in plugins and "gz-sim-sensors-system" in plugins
    walls = models["maze_walls"].findall("link")
    assert len(walls) == 30


def test_package_xml_and_entry_points():
    pkg = ET.parse(os.path.join(PKG, "package.xml")).getroot()
    assert pkg.find("name").text == "maze_voice"
    assert pkg.find("export/build_type").text == "ament_python"
    setup = open(os.path.join(PKG, "setup.py")).read()
    for mod in ("maze_voice.nodes.command_node:main", "maze_voice.nodes.voice_node:main"):
        assert mod in setup
        path = os.path.join(PKG, *mod.split(":")[0].split(".")) + ".py"
        tree = ast.parse(open(path).read())
        assert any(isinstance(n, ast.FunctionDef) and n.name == "main" for n in tree.body)


def test_launch_and_bridge_files_parse():
    ast.parse(open(os.path.join(PKG, "launch", "maze_voice.launch.py")).read())
    text = open(os.path.join(PKG, "config", "bridge.yaml")).read()
    for topic in ("/model/maze_bot/cmd_vel", "/model/maze_bot/odometry", "/scan", "/clock"):
        assert topic in text


def test_core_modules_do_not_import_ros():
    for name in ("commands", "maze", "controller", "sim", "stt"):
        src = open(os.path.join(PKG, "maze_voice", name + ".py")).read()
        assert "rclpy" not in src, name
