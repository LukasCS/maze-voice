"""The browser copy (site/sim.js) must give the same answers as the Python package."""
import json
import os
import shutil
import subprocess

import pytest

from maze_voice.commands import Command as C, parse
from maze_voice.controller import plan_home
from maze_voice.maze import Maze
from maze_voice.sim import run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")

PHRASES = ["forward", "forward two", "Forward 3!", "please go forward four cells", "go", "go two", "back",
           "go back one", "reverse two", "turn left", "right", "turn right two", "left nine", "stop", "halt",
           "go home", "forward to", "hello", "", "forward 12", "turn"]


def node(script: str):
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, cwd=ROOT)
    return json.loads(out.stdout)


def test_parser_matches():
    js = node("const M=require('./site/sim.js'); console.log(JSON.stringify(%s.map(p=>M.parse(p))))"
              % json.dumps(PHRASES))
    py = [parse(p).to_dict() if parse(p) else None for p in PHRASES]
    assert js == py


SCRIPTS = {
    "route": None,
    "blocked": [C("forward", 5), C("right"), C("forward", 2)],
    "home": [C("forward", 2), C("right"), C("forward", 2), C("home")],
    "back": [C("forward", 2), C("back", 5)],
    "turns": [C("left", 2), C("right", 3), C("left")],
}


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_simulator_matches(name):
    m = Maze()
    cmds = SCRIPTS[name] or plan_home(m, m.start, 0, m.goal)
    py = run(cmds, m)
    js = node("const M=require('./site/sim.js'); console.log(JSON.stringify(M.run(%s)))"
              % json.dumps([c.to_dict() for c in cmds]))
    assert js["ticks"] == len(py["trajectory"])
    assert js["events"] == py["events"]
    assert js["endCell"] == py["end_cell"]
    for a, b in zip(js["endPose"], py["end_pose"]):
        assert abs(a - b) < 1e-4
