"""The recorded Gazebo run (site/runs/gazebo_run.json, written by tools/gazebo_run.py) must be labelled
honestly, use the project's maze, and show a robot that stayed in the corridors and reached GOAL."""
import json
import os

import pytest

from maze_voice.commands import parse
from maze_voice.maze import MAZE_TEXT, Maze

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = json.load(open(os.path.join(ROOT, "site", "runs", "gazebo_run.json"), encoding="utf-8"))
PKG = os.path.join(ROOT, "ros2_ws", "src", "maze_voice")


def test_labels_are_honest():
    assert RUN["banner"].startswith("Recording of a real run on ")
    assert "Gazebo" in RUN["banner"] and "speech synthesizer" in RUN["banner"] and "not by a person" in RUN["banner"]
    assert RUN["short_banner"].startswith("Recording of a real run, " + RUN["recorded_at"][:10])
    assert RUN["source"] == "gazebo"
    assert RUN["tool_versions"]["gz_sim"].startswith("8.")  # Gazebo Harmonic is gz-sim 8
    assert RUN["tool_versions"]["ros_distro"] == "jazzy"


def test_map_is_the_project_maze():
    assert RUN["maze_text"] == MAZE_TEXT


def test_audio_files_exist():
    for u in RUN["utterances"]:
        assert os.path.getsize(os.path.join(ROOT, "site", "runs", u["audio"])) > 1000


def test_transcripts_and_commands_agree():
    for u in RUN["utterances"]:
        cmd = parse(u["heard"] or "")
        assert (cmd.label() if cmd else None) == u["command"]
        assert u["correct"] == (cmd is not None and cmd == parse(u["said"]))
    assert RUN["result"]["correct_transcripts"] == sum(u["correct"] for u in RUN["utterances"])


def test_every_started_command_ended():
    started = [e["command"] for e in RUN["events"] if e["event"] == "started"]
    ended = [e["command"] for e in RUN["events"] if e["event"] in ("done", "blocked", "stopped")]
    assert started == ended


def test_robot_stayed_in_open_cells_and_reached_goal():
    maze = Maze()
    traj = RUN["trajectory"]
    assert all(abs(b["t"] - a["t"] - RUN["dt"]) < 0.011 for a, b in zip(traj, traj[1:]))
    for p in traj:
        r, c = maze.cell_of(p["x"], p["y"])
        assert not maze.is_wall(r, c), (p["t"], r, c)
    assert tuple(maze.cell_of(traj[-1]["x"], traj[-1]["y"])) == maze.goal
    assert RUN["result"]["reached_goal"]
    assert RUN["result"]["closest_wall_m"] > 0.1


@pytest.mark.parametrize("text", ['"wav_inbox"', "def check_inbox"])
def test_voice_node_has_the_inbox_mode(text):
    assert text in open(os.path.join(PKG, "maze_voice", "nodes", "voice_node.py"), encoding="utf-8").read()


def test_launch_file_has_headless_and_inbox_arguments():
    src = open(os.path.join(PKG, "launch", "maze_voice.launch.py"), encoding="utf-8").read()
    assert 'DeclareLaunchArgument("headless"' in src and "--headless-rendering" in src
    assert 'DeclareLaunchArgument("wav_inbox"' in src
