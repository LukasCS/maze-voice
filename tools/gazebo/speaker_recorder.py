#!/usr/bin/env python3
"""ROS 2 node for the recorded Gazebo run: a scripted speaker plus a logger. Runs inside the ROS 2 container.

The speaker behaves like a person watching the robot in Gazebo. When the robot is idle (0.5 s of simulated
time after the last command finished), it looks at the robot's cell and heading from /odom, takes the first
step of the shortest route to GOAL (maze_voice.controller.plan_home) and says it: the phrase is synthesized
by the espeak-ng library (tools/espeak_lib.py) into a WAV file that is dropped into the voice node's inbox.
From there the normal pipeline runs: voice_node transcribes the WAV with PocketSphinx and publishes
voice_text, command_node parses it and drives the robot in Gazebo through cmd_vel. The speaker never
publishes a command itself, so a misheard phrase moves the robot wrongly and the next phrase corrects it.

The logger writes, in simulated time from the first pose: the pose every 0.05 s (from /odom, shifted to the
maze frame as command_node does), the lidar distance ahead, behind, left and right (from /scan), every
phrase said and what was heard, and every event command_node published.

    python3 speaker_recorder.py OUT_DIR INBOX_DIR
"""
import datetime
import json
import math
import os
import sys
import time

import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.parameter import Parameter
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # tools/
from espeak_lib import Espeak  # noqa: E402

from maze_voice.commands import parse  # noqa: E402
from maze_voice.controller import heading_index, plan_home  # noqa: E402
from maze_voice.maze import MAZE_TEXT, Maze  # noqa: E402
from maze_voice.nodes.command_node import sector_min, yaw_from_quaternion  # noqa: E402

WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
MAX_UTTERANCES = 40
MAX_SIM_SECONDS = 900
WAIT_HEARD_WALL_S = 30
END_KINDS = ("done", "blocked", "stopped", "ignored")


def phrase_for(cmd):
    if cmd.kind == "forward":
        return f"forward {WORDS[cmd.amount]}"
    if cmd.kind in ("left", "right") and cmd.amount == 1:
        return f"turn {cmd.kind}"
    if cmd.kind == "left" and cmd.amount == 2:
        return "turn left two"
    raise ValueError(cmd)


class SpeakerRecorder(Node):
    def __init__(self, out_dir, inbox):
        super().__init__("maze_voice_speaker", parameter_overrides=[Parameter("use_sim_time", value=True)])
        self.out_dir, self.inbox = out_dir, inbox
        self.maze = Maze()
        self.origin = self.maze.cell_center(*self.maze.start)
        self.voice = Espeak()
        self.pose = None
        self.rays = None
        self.closest = float("inf")
        self.t0 = None
        self.utterances, self.events, self.traj = [], [], []
        self.state = "idle"
        self.idle_since = 0.0
        self.sent_wall = 0.0
        self.finished = False
        self.result_note = ""
        self.create_subscription(Odometry, "odom", self.on_odom, 10)
        self.create_subscription(LaserScan, "scan", self.on_scan, 10)
        self.create_subscription(String, "voice_text", self.on_text, 10)
        self.create_subscription(String, "voice_events", self.on_event, 10)
        self.create_timer(0.05, self.tick)
        self.wall_start = time.time()

    def now(self):
        return self.get_clock().now().nanoseconds / 1e9

    def t(self):
        return round(self.now() - self.t0, 2) if self.t0 is not None else 0.0

    def on_odom(self, msg):
        p = msg.pose.pose
        self.pose = (self.origin[0] + p.position.x, self.origin[1] + p.position.y, yaw_from_quaternion(p.orientation))

    def on_scan(self, msg):
        w = math.radians(10)
        cap = lambda r: min(r, msg.range_max)  # noqa: E731
        self.rays = [round(cap(sector_min(msg, a, w)), 3) for a in (0.0, math.pi, math.pi / 2, -math.pi / 2)]
        valid = [r for r in msg.ranges if msg.range_min <= r <= msg.range_max]
        if valid and self.t0 is not None:
            self.closest = min(self.closest, min(valid))

    def on_text(self, msg):
        if self.state != "wait_heard" or not self.utterances:
            return
        u = self.utterances[-1]
        cmd = parse(msg.data)
        u.update(heard=msg.data, command=cmd.label() if cmd else None, correct=cmd == parse(u["said"]),
                 heard_after_s=round(time.time() - self.sent_wall, 2))
        self.state = "wait_done" if cmd else "idle"
        self.idle_since = self.now()

    def on_event(self, msg):
        if msg.data.startswith("not understood"):
            kind, rest = "not understood", msg.data.partition(": ")[2]
        else:
            kind, _, rest = msg.data.partition(" ")
        self.events.append({"t": self.t(), "event": kind, "command": rest})
        if self.state == "wait_done" and kind in END_KINDS:
            self.state = "idle"
            self.idle_since = self.now()

    def tick(self):
        if self.finished or self.pose is None or self.rays is None:
            return
        if self.t0 is None:
            self.t0 = self.now()
            self.idle_since = self.now()
        x, y, th = self.pose
        self.traj.append({"t": self.t(), "x": round(x, 4), "y": round(y, 4), "th": round(th, 4), "rays": self.rays})
        if self.t() > MAX_SIM_SECONDS:
            return self.finish("stopped after the simulated time limit")
        if self.state == "wait_heard" and time.time() - self.sent_wall > WAIT_HEARD_WALL_S:
            return self.finish("the voice node did not answer within 30 s")
        if self.state != "idle" or self.now() - self.idle_since < 0.5:
            return
        cell = self.maze.cell_of(x, y)
        plan = plan_home(self.maze, cell, heading_index(th), self.maze.goal)
        if not plan:
            return self.finish("goal reached" if tuple(cell) == self.maze.goal else "no route from here")
        if len(self.utterances) >= MAX_UTTERANCES:
            return self.finish(f"stopped after {MAX_UTTERANCES} phrases")
        said = phrase_for(plan[0])
        name = f"g{len(self.utterances) + 1:02d}.wav"
        tmp = os.path.join(self.inbox, name + ".part")
        secs = self.voice.to_wav(said, tmp)
        # a copy for the replay page, then hand the file to the voice node in one rename
        with open(tmp, "rb") as src, open(os.path.join(self.out_dir, name), "wb") as dst:
            dst.write(src.read())
        os.rename(tmp, os.path.join(self.inbox, name))
        self.sent_wall = time.time()
        self.utterances.append({"t": self.t(), "said": said, "heard": None, "command": None, "correct": False,
                                "audio": name, "audio_seconds": round(secs, 2)})
        self.get_logger().info(f"said {said!r} at {self.t()} s")
        self.state = "wait_heard"

    def finish(self, note):
        self.finished = True
        self.result_note = note
        self.get_logger().info(f"finished: {note}")


def main():
    out_dir, inbox = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(inbox, exist_ok=True)
    rclpy.init()
    node = SpeakerRecorder(out_dir, inbox)
    while rclpy.ok() and not node.finished and time.time() - node.wall_start < 1800:
        rclpy.spin_once(node, timeout_sec=0.1)
    if not node.finished:
        node.finish("stopped after 30 minutes of wall-clock time")
    maze = node.maze
    end_cell = maze.cell_of(node.pose[0], node.pose[1]) if node.pose else None
    run = {
        "recorded_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "speech_engine": "PocketSphinx (offline, command grammar), in the ROS 2 voice node",
        "espeak_ng_library": node.voice.version,
        "maze_text": MAZE_TEXT, "cell": maze.cell, "dt": 0.05,
        "utterances": node.utterances, "events": node.events, "trajectory": node.traj,
        "result": {"reached_goal": end_cell is not None and tuple(end_cell) == maze.goal,
                   "end_cell": list(end_cell) if end_cell else None, "note": node.result_note,
                   "seconds": node.traj[-1]["t"] if node.traj else 0,
                   "closest_wall_m": round(node.closest, 3),
                   "correct_transcripts": sum(1 for u in node.utterances if u["correct"]),
                   "utterances": len(node.utterances),
                   "wall_clock_seconds": round(time.time() - node.wall_start, 1)},
    }
    with open(os.path.join(out_dir, "gazebo_run_raw.json"), "w") as f:
        json.dump(run, f, indent=1)
    r = run["result"]
    print(f"RESULT {r['note']}: {r['correct_transcripts']}/{r['utterances']} heard right, "
          f"goal {'reached' if r['reached_goal'] else 'not reached'}, {r['seconds']} simulated s", flush=True)
    node.destroy_node()
    rclpy.try_shutdown()


if __name__ == "__main__":
    main()
