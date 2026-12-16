# Maze Voice

Steer a maze robot with spoken commands: "forward two", "turn right", "stop", "go home".
A ROS 2 package for a simulated robot in Gazebo, with offline speech-to-text, plus a
browser version that runs in the tab with no server.

**Pages:** https://lukascs.github.io/maze-voice/ (live demo) and
https://lukascs.github.io/maze-voice/replay.html (recorded run)

> **What has and has not run.** ROS 2 and Gazebo could not be installed in the workspace where this
> was built (the ROS package server was refused by the network), so **the ROS 2 nodes and the Gazebo
> world have not been run yet**. Everything they decide comes from a small Python core
> (parser, controller, map) that has been run and tested, and that also drives a 2D simulator.
> The recorded run on the replay page is a recording of that **2D simulator, not of Gazebo**.

## What it is

```
 microphone ──► voice_node ──"forward two"──► command_node ──Twist──► Gazebo robot (diff drive)
   (PocketSphinx or Vosk, offline,             (parser + Driver)  ◄──odom, 360° lidar──┘
    limited to the command grammar)
```

- **Speech-to-text, offline and free.** PocketSphinx 5.1.1 with its bundled US English model, limited by a
  JSGF grammar to the phrases the robot understands. A Vosk path (vosk-model-small-en-us-0.15 with a phrase
  list) is written too, but has not been run, because the model download was refused in the build workspace.
- **Command parser** (`maze_voice/commands.py`): "please go forward four cells" -> forward 4, "turn left" ->
  left, "go home" -> plan a route back to the start.
- **Driver** (`maze_voice/controller.py`): each tick it takes the pose and the front/back distances and returns
  a speed and a turn rate. It drives whole cells, turns in quarter turns, stops 0.2 m before a wall and clears
  the queue, and plans "go home" with a breadth-first search over the map.
- **ROS 2 nodes** (`maze_voice/nodes/`): `voice_node` (microphone or WAV files -> `voice_text`) and
  `command_node` (`voice_text` + `odom` + `scan` -> `cmd_vel` at 20 Hz). Launch file starts Gazebo Harmonic,
  the ros_gz bridge and both nodes. The world file is written from the same map text by `tools/make_world.py`.
- **Browser version** (`site/`): `sim.js` is the same parser, Driver and simulator written again in
  JavaScript. A test runs both in the same commands and checks they give the same events and end pose.
  Commands are typed, or spoken through the browser's Web Speech API where the browser has one.

## Why it proves the skill (Robotics, ROS)

It is a full ROS 2 package laid out the standard way (ament_python, `package.xml`, entry points, launch file,
bridge config, SDF world with a diff-drive plugin and a GPU lidar), with the robot logic kept out of the ROS
callbacks so it can be tested without ROS. The voice pipeline is local and free, and its accuracy is measured
rather than assumed.

## One command

```bash
pip install -r requirements.txt        # pocketsphinx, pytest (vosk and sounddevice are optional)
sudo apt-get install espeak-ng ffmpeg  # speech synthesizer used for the tests, and audio conversion
python3 tools/see_it_run.py            # prints each check, exit 0 when everything passes
```

Open `site/index.html` (any static server, or the Pages link) for the live demo.

On a machine with ROS 2 Jazzy and Gazebo Harmonic (not run yet):

```bash
cd ros2_ws && colcon build --symlink-install && source install/setup.bash
ros2 launch maze_voice maze_voice.launch.py
# no microphone? send text instead:
ros2 topic pub --once /voice_text std_msgs/msg/String "{data: 'forward two'}"
```

## Measured numbers

All numbers come from runs on 2026-12-16 in the build workspace (Linux x86-64). `python3 tools/prove.py`
measures them again.

| What | Result | Command |
|---|---|---|
| Tests | 57 of 57 pass | `python3 -m pytest -q tests` |
| One-command check | 9 of 9 checks pass | `python3 tools/see_it_run.py` |
| Speech, all phrases | 128 of 156 commands right (82.1%): 26 phrases x 2 synthesized voices x 3 speeds | `python3 tools/speech_eval.py` |
| Speech, US English voice | 75 of 78 right; the British English voice: 53 of 78 (mostly "back" heard as "stop" or "right") | same |
| Speech time | median 30.4 ms per phrase, max 48.6 ms (PocketSphinx, one CPU core) | same |
| Noise floor step | adding 0.3 s of quiet and a +-40 noise floor to the audio raises the right answers from 76 to 128 of 156 | `python3 tools/speech_eval.py --no-noise-floor` (76) and `python3 tools/speech_eval.py` (128) |
| Route, Python 2D simulator | 19 commands from START to GOAL, 76.4 simulated seconds, 0 wall bumps | `python3 tools/prove.py` |
| Route, browser copy | same 1,528 ticks and same events as Python | `python3 -m pytest -q tests/test_parity.py` |
| Recorded run | 19 of 19 spoken commands transcribed right, goal reached in 84.75 simulated s, 0 bumps, 1,695 logged ticks | `python3 tools/record_run.py` (recorded 2026-12-16 17:30 UTC) |

The speech numbers use a speech synthesizer (espeak-ng), not people. They show how well the grammar and the
decoder tell the commands apart; they are not a measure for real voices in a real room, which has not been
measured yet.

## The recorded run

`tools/record_run.py` makes `site/runs/`. A scripted speaker watches the robot the way a person would: before
each phrase it looks at the robot's cell and heading and says the next step of the shortest route. The phrase is
spoken by espeak-ng, transcribed by PocketSphinx, and only the transcript goes to the Driver. Every tick's pose
and the four distances the simulator measures (front, back, left, right; the 2D simulator has no full laser scan),
the map, each transcript with its timing, and the audio clips are saved. `tests/test_recorded_run.py` replays the
logged transcripts through the simulator and checks it produces the logged poses and distances, so the file is
known to come from this code.

An earlier recording, before the noise floor fix, heard "forward six" as "forward three" twice; the scripted
speaker then said "forward three" from where the robot really was, and the robot still reached the goal.

## Tested versions

- Python 3.13.18, pocketsphinx 5.1.1 (bundled en-us model), pytest 9.2.0
- espeak-ng 1.51, ffmpeg 6.1.1
- Node 22.23.5 (parity test, syntax check) and @napi-rs/canvas 1.2.1 (screenshots only)
- Ubuntu 24.04, x86-64
- Written for ROS 2 Jazzy and Gazebo Harmonic, **not run yet** with either.

## Not run yet

- **ROS 2 nodes and the launch file.** ROS 2 could not be installed (packages.ros.org was refused by the build
  workspace's network). The node files compile and the package files are checked by tests, but no ROS node has
  been started. CI has a `ros2-build` job (`colcon build` in the `ros:jazzy-ros-base` container) that has not run.
- **Gazebo.** The world `worlds/maze.sdf` is generated and checked as valid XML with the expected models, but has
  never been loaded in Gazebo. The wheel, lidar and bridge settings are untested.
- **Vosk.** The code is in `stt.py`, but the model download (alphacephei.com) was refused, so Vosk has not
  transcribed anything here.
- **A real microphone and a real voice.** All speech in the tests and the recording is synthesized.
- **The pages in a browser.** No browser could be opened in the build workspace. The pages were served by a
  static server and every file returned HTTP 200, and their scripts pass `node --check`. The screenshots in
  `shots/` were made by running the page's own drawing code (`site/sim.js`, `site/draw.js`) in Node with a canvas
  library (`tools/shots/render_shots.js`), so they show the canvas but not the text box and buttons under it.
- **Web Speech in the live demo.** Not tried (needs a browser and a microphone). Chrome and Edge send that audio
  to their own speech service; Firefox has no speech recognition, so typing is the fallback.
- **CI and GitHub Pages.** The workflow is written with actions pinned by commit SHA but has not run.

## Layout

```
ros2_ws/src/maze_voice/
  maze_voice/commands.py, maze.py, controller.py, sim.py, stt.py   core, no ROS imports
  maze_voice/nodes/voice_node.py, command_node.py                  ROS 2 nodes
  launch/maze_voice.launch.py, config/bridge.yaml, worlds/maze.sdf
site/          index.html (live demo), replay.html (recorded run), sim.js, draw.js, runs/
tests/         pytest: parser, controller, parity with the browser copy, world and package files, speech, replay log
tools/         see_it_run.py, prove.py, speech_eval.py, record_run.py, make_world.py, shots/render_shots.js
shots/         5 PNGs at 1280x800
```

Data: the maze and every phrase are invented for this project; no personal data is used.

MIT license.
