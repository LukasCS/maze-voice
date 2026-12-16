#!/usr/bin/env python3
"""Record a voice-driven run of the 2D simulator for site/replay.html.

What happens, in order:
1. A scripted speaker watches the robot like a person would: before each
   phrase it looks at the robot's cell and heading and says the next step of
   the shortest route to GOAL ("forward two", "turn right", ...). So when a
   phrase is misheard, the next phrase corrects from where the robot really is.
2. Each phrase is spoken by the espeak-ng speech synthesizer into a WAV file.
3. PocketSphinx transcribes each WAV offline, limited to the command grammar.
4. The transcript (not the original phrase) is parsed and given to the Driver,
   which steers the 2D simulator. The next phrase is spoken 0.5 s after the
   robot finishes the previous command.
5. Every tick (pose, and the four distances front, back, left, right that the
   simulator measures in place of a laser scan), the map, every transcript and the timings are written to
   site/runs/run.js and site/runs/run.json, and the WAVs to site/runs/.

This is a recording of the 2D simulator in this repository, not of Gazebo.

    python3 tools/record_run.py
"""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from speech import ROOT, have_tools, synthesize, tool_versions  # noqa: E402

from maze_voice.commands import parse  # noqa: E402
from maze_voice.controller import Driver, heading_index, plan_home  # noqa: E402
from maze_voice.maze import MAZE_TEXT, Maze  # noqa: E402
from maze_voice.sim import DT, SimRobot  # noqa: E402
from maze_voice.stt import PocketSphinxRecognizer, read_wav  # noqa: E402

OUT = os.path.join(ROOT, "site", "runs")
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}


def phrase_for(cmd):
    if cmd.kind == "forward":
        return f"forward {WORDS[cmd.amount]}"
    if cmd.kind in ("left", "right") and cmd.amount == 1:
        return f"turn {cmd.kind}"
    if cmd.kind == "left" and cmd.amount == 2:
        return "turn left two"
    raise ValueError(cmd)


def main():
    missing = have_tools()
    if missing:
        sys.exit("missing: " + ", ".join(missing))
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".wav"):
            os.remove(os.path.join(OUT, f))
    maze = Maze()
    max_utterances = 40

    rec = PocketSphinxRecognizer()
    robot = SimRobot(maze)
    driver = Driver(maze)
    utterances, events, traj = [], [], []
    t, idle_since, k = 0.0, 0.0, 0
    started = time.time()
    while t < 400:
        busy = driver.busy()
        plan = [] if busy else plan_home(maze, maze.cell_of(robot.x, robot.y), heading_index(robot.th), maze.goal)
        if not busy and plan and k < max_utterances and t - idle_since >= 0.5:
            said = phrase_for(plan[0])
            name = f"utt{k + 1:02d}.wav"
            path = os.path.join(OUT, name)
            synthesize(said, path)
            pcm = read_wav(path)
            t0 = time.perf_counter()
            heard = rec.transcribe_pcm(pcm)
            ms = (time.perf_counter() - t0) * 1000
            cmd = parse(heard)
            intended = parse(said)
            utterances.append({
                "t": round(t, 2), "said": said, "heard": heard,
                "command": cmd.label() if cmd else None, "correct": cmd == intended,
                "audio": name, "audio_seconds": round(len(pcm) / 32000, 2), "recognition_ms": round(ms, 1),
            })
            if cmd:
                driver.push(cmd)
            k += 1
            busy = driver.busy()
        if not busy and (not plan or k >= max_utterances):
            break
        front, back, left, right = robot.sense()
        v, w = driver.update(robot.pose, front, back)
        for kind, label in driver.take_events():
            events.append({"t": round(t, 2), "event": kind, "command": label})
        robot.step(v, w)
        traj.append({"t": round(t, 2), "x": round(robot.x, 4), "y": round(robot.y, 4), "th": round(robot.th, 4),
                     "rays": [round(front, 3), round(back, 3), round(left, 3), round(right, 3)]})
        if driver.busy():
            idle_since = t
        t += DT

    end_cell = maze.cell_of(robot.x, robot.y)
    when = datetime.datetime.now(datetime.timezone.utc)
    versions = tool_versions()
    day = when.strftime("%Y-%m-%d")
    run = {
        "recorded_at": when.strftime("%Y-%m-%d %H:%M UTC"),
        "banner": (f"Recording of a real run on {day} (UTC). tools/record_run.py drove the 2D simulator in this "
                   f"repository with commands spoken by a speech synthesizer (espeak-ng {versions['espeak-ng']}) and "
                   f"transcribed offline by PocketSphinx {versions['pocketsphinx']}. This is not a Gazebo run: "
                   "the Gazebo run has not been done yet."),
        "short_banner": f"Recording of a real run, {day}: 2D simulator, synthesized voice, PocketSphinx. Not Gazebo.",
        "speech_engine": f"PocketSphinx {versions['pocketsphinx']} (offline, command grammar)",
        "tool_versions": versions,
        "maze_text": MAZE_TEXT, "cell": maze.cell, "dt": DT,
        "utterances": utterances, "events": events, "trajectory": traj,
        "result": {"reached_goal": tuple(end_cell) == maze.goal, "end_cell": list(end_cell),
                   "seconds": round(t, 2), "bumps": robot.bumps,
                   "correct_transcripts": sum(u["correct"] for u in utterances),
                   "utterances": len(utterances),
                   "wall_clock_seconds": round(time.time() - started, 2)},
    }
    with open(os.path.join(OUT, "run.json"), "w") as f:
        json.dump(run, f, indent=1)
    with open(os.path.join(OUT, "run.js"), "w") as f:
        f.write("// Written by tools/record_run.py. Do not edit.\nwindow.MAZE_VOICE_RUN = ")
        json.dump(run, f, separators=(",", ":"))
        f.write(";\n")
    r = run["result"]
    print(f"{r['correct_transcripts']}/{r['utterances']} transcripts correct, reached goal: {r['reached_goal']}, "
          f"{r['seconds']} simulated s, {r['bumps']} bumps, {len(traj)} ticks logged")
    for u in utterances:
        mark = "ok " if u["correct"] else "BAD"
        print(f"  {mark} said {u['said']!r:20} heard {u['heard']!r:22} -> {u['command']}  ({u['recognition_ms']} ms)")


if __name__ == "__main__":
    main()
