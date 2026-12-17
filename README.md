# Maze Voice

Steer a maze robot with spoken commands: "forward two", "turn right", "stop", "go home".
A ROS 2 package for a simulated robot in Gazebo, with offline speech-to-text, plus a
browser version that runs in the tab with no server.

**Pages:** https://lukascs.github.io/maze-voice/ (live demo),
https://lukascs.github.io/maze-voice/gazebo.html (recorded Gazebo run) and
https://lukascs.github.io/maze-voice/replay.html (recorded 2D simulator run)

> **What has and has not run.** On 2026-12-17 the ROS 2 nodes ran in **Gazebo Harmonic with ROS 2 Jazzy**
> (headless, in the official ROS Docker image `osrf/ros:jazzy-desktop-full`): 19 spoken commands, all 19
> transcribed right by the voice node, and the robot reached GOAL. That run is recorded and played back on
> `gazebo.html`, labelled as a recording. The phrases were spoken by a speech synthesizer, not a person, and
> no real microphone or real robot was used. The earlier recording on `replay.html` (2026-12-16) is of the
> 2D simulator, not of Gazebo.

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
- **ROS 2 nodes** (`maze_voice/nodes/`): `voice_node` (microphone, a WAV list, or a folder of WAV files
  dropped in by another program -> `voice_text`) and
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

Record a new Gazebo run (needs only Docker; ROS 2 and Gazebo run in the official ROS image):

```bash
python3 tools/gazebo_run.py            # writes site/runs/gazebo_run.json, .js and site/runs/gazebo/*.wav
python3 tools/see_it_run.py --gazebo   # the same, then all the checks above
```

On a machine with ROS 2 Jazzy and Gazebo Harmonic installed:

```bash
cd ros2_ws && colcon build --symlink-install && source install/setup.bash
ros2 launch maze_voice maze_voice.launch.py                       # Gazebo window, microphone input
ros2 launch maze_voice maze_voice.launch.py headless:=true wav_inbox:=/tmp/inbox   # no window, WAV files in
# no microphone? send text instead:
ros2 topic pub --once /voice_text std_msgs/msg/String "{data: 'forward two'}"
```

## The recorded Gazebo run

`tools/gazebo_run.py` starts the official ROS image, installs the two Python packages the voice pipeline
needs (pocketsphinx 5.1.1, built from source because there is no wheel for the image's Python 3.12, and
espeakng-loader 0.2.4, which ships the espeak-ng 1.52 library), builds the package with colcon and runs
`ros2 launch maze_voice maze_voice.launch.py headless:=true wav_inbox:=/tmp/inbox`. That starts the Gazebo
server with `worlds/maze.sdf` (GPU lidar rendered off-screen), the ros_gz bridge, `voice_node` and
`command_node`.

`tools/gazebo/speaker_recorder.py` is the scripted speaker. When the robot has been idle for 0.5 simulated
seconds, it reads the robot's cell and heading from `/odom`, takes the first step of the shortest route to
GOAL and speaks it into a WAV file (espeak-ng library through `tools/espeak_lib.py`, US English, 140 words per
minute, resampled to 16 kHz). It drops the file into the voice node's inbox and does nothing else: the voice
node transcribes it with PocketSphinx, `command_node` parses the text and drives the robot through `cmd_vel`.
The recorder logs the pose every 0.05 simulated seconds, the lidar distance ahead, behind, left and right,
every phrase and transcript, and every event `command_node` publishes. `tests/test_gazebo_run.py` checks the
log: labels, map, audio files, transcripts against commands, every started command ended, and every pose in
an open cell with the last one on GOAL.

Result of the run recorded 2026-12-17 22:10 UTC: 19 of 19 phrases heard as said, 19 commands started and
19 done (0 blocked), GOAL reached after 88.85 simulated seconds, closest lidar distance to a wall 0.176 m,
1,778 poses logged, 89.6 s on the wall clock. A second run the same evening (not kept) gave 19 of 19 heard right, GOAL after 87.8 simulated
seconds, closest lidar distance 0.183 m.

Poses come from the diff-drive plugin's odometry, as `command_node` sees them; Gazebo's own ground-truth pose
was not logged.

## Measured numbers

The numbers come from runs on 2026-12-16 (and the Gazebo run on 2026-12-17) in the build workspace (Linux
x86-64). `python3 tools/prove.py` measures them again and re-checks both recorded logs.

| What | Result | Command |
|---|---|---|
| Tests | 57 of 57 pass (2026-12-16); 66 with the Gazebo-run tests, see "Tested versions" for the 2026-12-17 result | `python3 -m pytest -q tests` |
| One-command check | 9 of 9 checks pass (2026-12-16); 10 checks since the Gazebo run was added | `python3 tools/see_it_run.py` |
| Speech, all phrases | 128 of 156 commands right (82.1%): 26 phrases x 2 synthesized voices x 3 speeds | `python3 tools/speech_eval.py` |
| Speech, US English voice | 75 of 78 right; the British English voice: 53 of 78 (mostly "back" heard as "stop" or "right") | same |
| Speech time | median 30.4 ms per phrase, max 48.6 ms (PocketSphinx, one CPU core) | same |
| Noise floor step | adding 0.3 s of quiet and a +-40 noise floor to the audio raises the right answers from 76 to 128 of 156 | `python3 tools/speech_eval.py --no-noise-floor` (76) and `python3 tools/speech_eval.py` (128) |
| Route, Python 2D simulator | 19 commands from START to GOAL, 76.4 simulated seconds, 0 wall bumps | `python3 tools/prove.py` |
| Route, browser copy | same 1,528 ticks and same events as Python | `python3 -m pytest -q tests/test_parity.py` |
| Recorded run, 2D simulator | 19 of 19 spoken commands transcribed right, goal reached in 84.75 simulated s, 0 bumps, 1,695 logged ticks | `python3 tools/record_run.py` (recorded 2026-12-16 17:30 UTC) |
| Recorded run, Gazebo Harmonic + ROS 2 Jazzy | 19 of 19 phrases heard right by the voice node, 19 commands done, 0 blocked, goal reached in 88.85 simulated s, closest lidar distance 0.176 m | `python3 tools/gazebo_run.py` (recorded 2026-12-17 22:10 UTC) |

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
- Node 22.23.5 (parity test, syntax check) and @napi-rs/canvas 1.2.1 (screenshots 1 to 3)
- Ubuntu 24.04, x86-64
- ROS 2 and Gazebo came as the official Docker image from Docker Hub, not from apt: on 2026-12-16 the build
  workspace's network refused packages.ros.org.
- Gazebo run (2026-12-17): Docker 29.10.1, image `osrf/ros:jazzy-desktop-full` (digest in `tools/gazebo_run.py`):
  ROS 2 Jazzy, Gazebo Sim 8.11.0 (Harmonic), ros_gz 1.0.22, Ubuntu 24.04.4, Python 3.12.3; pocketsphinx 5.1.1,
  espeakng-loader 0.2.4 (espeak-ng library 1.52.0), pip 26.3.1. The phrases there come from the espeak-ng
  1.52 library resampled in Python, not from the espeak-ng 1.51 program and ffmpeg used for the 2D run.
- Screenshots 4 and 5: Chromium in `mcr.microsoft.com/playwright:v1.66.0-noble`, playwright-core 1.66.0
- On 2026-12-17 the build workspace had no espeak-ng program and no pocketsphinx for its own Python, so the
  one-command check passed 9 of 10 there (the tools check failed), and pytest gave 58 passed and 8 speech
  tests skipped. In the ROS image the same tests gave 52 passed and 14 skipped (no espeak-ng program and no
  Node there). The speech tests last passed on 2026-12-16; `python3 tools/see_it_run.py` with the tools
  installed runs them.

## Not run yet

- **Gazebo with a window.** Gazebo has run only headless (server only, lidar rendered off-screen). The launch
  file's default (`headless:=false`) opens the Gazebo window; that has not been tried.
- **The voice node with a microphone, and the `wav_files` list mode.** In Gazebo the voice node ran in its
  `wav_inbox` mode only.
- **Vosk.** The code is in `stt.py`, but the model download (alphacephei.com) was refused, so Vosk has not
  transcribed anything here.
- **A real microphone and a real voice.** All speech in the tests and both recordings is synthesized.
- **The live demo in a browser.** Only `gazebo.html` has been opened in a browser (Chromium, for screenshots 4
  and 5 with `tools/shots/browser_shots.js`). Screenshots 1 to 3 of the live demo were made by running the page's
  own drawing code in Node with a canvas library (`tools/shots/render_shots.js`), so they show the canvas but
  not the text box and buttons under it. All pages are served by a static server in the one-command check.
- **Web Speech in the live demo.** Not tried (needs a browser and a microphone). Chrome and Edge send that audio
  to their own speech service; Firefox has no speech recognition, so typing is the fallback.
- **CI and GitHub Pages.** The workflow is written with actions pinned by commit SHA but has not run. It now
  also has a `gazebo-run` job that records a new Gazebo run with `tools/gazebo_run.py`.

## Layout

```
ros2_ws/src/maze_voice/
  maze_voice/commands.py, maze.py, controller.py, sim.py, stt.py   core, no ROS imports
  maze_voice/nodes/voice_node.py, command_node.py                  ROS 2 nodes
  launch/maze_voice.launch.py, config/bridge.yaml, worlds/maze.sdf
site/          index.html (live demo), gazebo.html (recorded Gazebo run), replay.html (recorded 2D run),
               sim.js, draw.js, runs/ (run.json, gazebo_run.json, WAVs)
tests/         pytest: parser, controller, parity with the browser copy, world and package files, speech, replay log
tools/         see_it_run.py, prove.py, speech_eval.py, record_run.py, make_world.py, gazebo_run.py,
               espeak_lib.py, gazebo/speaker_recorder.py, shots/render_shots.js, shots/browser_shots.js
shots/         5 PNGs at 1280x800
```

Data: the maze and every phrase are invented for this project; no personal data is used.

MIT license.
