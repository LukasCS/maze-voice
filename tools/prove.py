#!/usr/bin/env python3
"""Re-measure every number stated in README.md and print them.

    python3 tools/prove.py

1. Speech: tools/speech_eval.py (26 phrases x 2 voices x 3 speeds, synthesized).
2. Route: the planned START-to-GOAL route in the Python simulator and in the
   browser copy (Node), with simulated time and wall bumps.
3. Recorded run: re-checks site/runs/run.json (does not record a new one;
   run tools/record_run.py for that).
4. Recorded Gazebo run: re-checks site/runs/gazebo_run.json (does not record a new one;
   run tools/gazebo_run.py for that, which needs Docker).
"""
import json
import os
import subprocess
import sys
import time

# Windows: npm and npx are .cmd files that subprocess finds only by full path, and program
# output is UTF-8 while Python reads it as the Windows code page by default.
if sys.platform == "win32":
    import shutil as _shutil
    _subprocess_run = subprocess.run
    _subprocess_popen = subprocess.Popen

    def _win_args(cmd, kw):
        if isinstance(cmd, (list, tuple)) and cmd and not kw.get("shell"):
            found = _shutil.which(str(cmd[0]))
            if found:
                cmd = [found, *cmd[1:]]
        if kw.get("text") or kw.get("universal_newlines"):
            kw.setdefault("encoding", "utf-8")
            kw.setdefault("errors", "replace")
        return cmd, kw

    def _run(cmd, *args, **kw):
        cmd, kw = _win_args(cmd, kw)
        return _subprocess_run(cmd, *args, **kw)

    class _Popen(_subprocess_popen):
        def __init__(self, cmd, *args, **kw):
            cmd, kw = _win_args(cmd, kw)
            super().__init__(cmd, *args, **kw)

    subprocess.run = _run
    subprocess.Popen = _Popen


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from speech import ROOT  # noqa: E402

import speech_eval  # noqa: E402
from maze_voice.controller import plan_home  # noqa: E402
from maze_voice.maze import Maze  # noqa: E402
from maze_voice.sim import run  # noqa: E402


def main():
    t0 = time.perf_counter()
    s = speech_eval.evaluate()
    print(f"speech: {s['correct']}/{s['total']} commands right ({s['accuracy_percent']}%); "
          f"by voice {s['by_voice']}; median {s['median_recognition_ms']} ms, max {s['max_recognition_ms']} ms per phrase")

    raw = speech_eval.evaluate(noise_floor=False)
    print(f"speech without the noise floor step: {raw['correct']}/{raw['total']} right")

    m = Maze()
    plan = plan_home(m, m.start, 0, m.goal)
    py = run(plan, m)
    js = json.loads(subprocess.run(
        ["node", "-e", "const M=require('./site/sim.js');const m=new M.Maze();"
         "console.log(JSON.stringify(M.run(M.planHome(m,m.start,0,m.goal),m)))"],
        cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    same = js["ticks"] == len(py["trajectory"]) and js["events"] == py["events"]
    print(f"route: {len(plan)} commands, Python sim {py['seconds']} simulated s, {py['bumps']} bumps, "
          f"goal {py['reached_goal']}; browser copy {js['ticks'] * 0.05:.2f} s, same events: {same}")

    rec = json.load(open(os.path.join(ROOT, "site", "runs", "run.json")))
    r = rec["result"]
    ms = sorted(u["recognition_ms"] for u in rec["utterances"])
    print(f"recorded run ({rec['recorded_at']}): {r['correct_transcripts']}/{r['utterances']} transcripts right, "
          f"goal {r['reached_goal']}, {r['seconds']} simulated s, {r['bumps']} bumps, "
          f"{len(rec['trajectory'])} logged ticks, median recognition {ms[len(ms) // 2]} ms")
    g = json.load(open(os.path.join(ROOT, "site", "runs", "gazebo_run.json"), encoding="utf-8"))
    r, v = g["result"], g["tool_versions"]
    maze = Maze()
    end = g["trajectory"][-1]
    print(f"recorded Gazebo run ({g['recorded_at']}, gz-sim {v['gz_sim']}, ROS 2 {v['ros_distro']}): "
          f"{r['correct_transcripts']}/{r['utterances']} phrases heard as said, "
          f"end cell {maze.cell_of(end['x'], end['y'])} (goal {maze.goal}), {r['seconds']} simulated s, "
          f"{len(g['trajectory'])} logged poses, closest lidar distance {r['closest_wall_m']} m")
    print(f"prove.py took {time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    main()
