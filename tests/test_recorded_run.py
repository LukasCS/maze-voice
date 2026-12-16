"""The replay log must be what this code produces: re-running the logged
transcripts through the simulator at the logged times gives the logged poses."""
import json
import os

from maze_voice.commands import parse
from maze_voice.controller import Driver
from maze_voice.maze import Maze
from maze_voice.sim import SimRobot

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = json.load(open(os.path.join(ROOT, "site", "runs", "run.json")))


def test_labels_are_honest():
    assert "Recording of a real run on " in RUN["banner"]
    assert "not a Gazebo run" in RUN["banner"]
    assert "Not Gazebo" in RUN["short_banner"]
    assert RUN["recorded_at"][:4] == "2026"


def test_map_is_the_project_maze():
    from maze_voice.maze import MAZE_TEXT
    assert RUN["maze_text"] == MAZE_TEXT


def test_audio_files_exist():
    for u in RUN["utterances"]:
        assert os.path.getsize(os.path.join(ROOT, "site", "runs", u["audio"])) > 1000


def test_log_replays_exactly():
    maze = Maze(RUN["maze_text"], RUN["cell"])
    robot, driver = SimRobot(maze), Driver(maze)
    pending = list(RUN["utterances"])
    for logged in RUN["trajectory"]:
        while pending and pending[0]["t"] <= logged["t"] + 1e-9:
            cmd = parse(pending.pop(0)["heard"])
            if cmd:
                driver.push(cmd)
        front, back, left, right = robot.sense()
        assert all(abs(a - b) < 1e-3 for a, b in zip((front, back, left, right), logged["rays"]))
        v, w = driver.update(robot.pose, front, back)
        driver.take_events()
        robot.step(v, w)
        assert abs(robot.x - logged["x"]) < 1e-3 and abs(robot.y - logged["y"]) < 1e-3, logged["t"]
    assert RUN["result"]["reached_goal"] == (tuple(maze.cell_of(robot.x, robot.y)) == maze.goal)
