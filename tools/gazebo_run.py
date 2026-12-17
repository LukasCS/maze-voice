#!/usr/bin/env python3
"""Record a voice-steered run of the robot in Gazebo Harmonic with ROS 2 Jazzy, for site/replay.html.

    python tools/gazebo_run.py                 record into site/runs/gazebo_run.json (+ .js and the WAVs)
    python tools/gazebo_run.py --deps DIR      use a folder that already holds pocketsphinx and espeakng_loader

Needs Docker, no account and no ROS on this machine. Everything runs in the official ROS image
osrf/ros:jazzy-desktop-full (pinned by digest below; it contains ROS 2 Jazzy, Gazebo Harmonic and ros_gz):
1. The two Python packages the voice pipeline needs, pocketsphinx 5.1.1 and espeakng-loader 0.2.4, are
   installed from PyPI into a Docker volume (maze-voice-pydeps) the first time. The image has no pip, so pip
   26.3.1 itself is fetched from PyPI as a wheel and run from that file. PocketSphinx has no wheel for the
   image's Python 3.12, so pip builds it from source (a few minutes, once).
2. colcon builds ros2_ws, then `ros2 launch maze_voice maze_voice.launch.py headless:=true wav_inbox:=...`
   starts the Gazebo server with the maze world (no window), the ros_gz bridge, voice_node and command_node.
3. tools/gazebo/speaker_recorder.py speaks each next step of the route to GOAL into the voice node's inbox
   and logs poses, lidar distances, transcripts and events until the robot reaches GOAL.
4. Back here the log is written to site/runs/gazebo_run.json and gazebo_run.js, with the WAVs in
   site/runs/gazebo/. Exit code 0 = the robot reached GOAL.
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
IMAGE = "osrf/ros:jazzy-desktop-full@sha256:ae7ad3ac243da1dfd8bd402a2fa08e149ffbf7a385013bd8ef798d0800accdc8"
PIP_VERSION = "26.3.1"
PY_PACKAGES = ["pocketsphinx==5.1.1", "espeakng-loader==0.2.4"]

INSIDE = r"""
set -o pipefail
export PYTHONPATH=/deps:$PYTHONPATH
if ! python3 -c "import pocketsphinx, espeakng_loader" 2>/dev/null; then
  echo "installing __PACKAGES__ into the deps volume (once)"
  python3 - <<'PY'
import json, urllib.request
info = json.load(urllib.request.urlopen("https://pypi.org/pypi/pip/__PIP__/json"))
url = next(u["url"] for u in info["urls"] if u["filename"].endswith("-py3-none-any.whl"))
urllib.request.urlretrieve(url, "/tmp/pip-__PIP__-py3-none-any.whl")
PY
  python3 /tmp/pip-__PIP__-py3-none-any.whl/pip install -q --no-cache-dir --target /deps __PACKAGES__ > /out/pip.log 2>&1 || { echo "pip failed"; tail -20 /out/pip.log; exit 3; }
fi
source /opt/ros/jazzy/setup.bash
mkdir -p /ws && cp -r /src/ros2_ws/src /ws/ && cd /ws
colcon build --packages-select maze_voice > /out/colcon.log 2>&1; echo "colcon exit $?"
source install/setup.bash
python3 - > /out/versions.json <<'PY'
import json, subprocess, sys
from importlib.metadata import version
def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
print(json.dumps({
  "ros_distro": "jazzy", "ros_gz_sim": sh("dpkg-query -W -f '${Version}' ros-jazzy-ros-gz-sim"),
  "gz_sim": sh("gz sim --versions | tail -1"), "python": sys.version.split()[0],
  "pocketsphinx": version("pocketsphinx"), "espeakng_loader": version("espeakng-loader"),
  "ubuntu": sh(". /etc/os-release && echo $VERSION")}))
PY
mkdir -p /tmp/inbox /out/run
ros2 launch maze_voice maze_voice.launch.py headless:=true wav_inbox:=/tmp/inbox > /out/launch.log 2>&1 &
L=$!
for i in $(seq 1 60); do timeout 3 ros2 topic echo --once /odom nav_msgs/msg/Odometry --field header > /dev/null 2>&1 && break; sleep 1; done
echo "odom after about ${i} s"
python3 /src/tools/gazebo/speaker_recorder.py /out/run /tmp/inbox 2>&1 | tee /out/recorder.log | grep -E "RESULT|finished|Traceback|Error"
kill -INT $L; sleep 3; pkill -f "gz sim" ; true
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--deps", help="folder holding pocketsphinx and espeakng_loader (instead of the volume)")
    args = ap.parse_args()
    out_site = ROOT / "site" / "runs"
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["docker", "run", "--rm", "-v", f"{ROOT}:/src:ro", "-v", f"{tmp}:/out",
               "-v", (f"{pathlib.Path(args.deps).resolve()}:/deps:ro" if args.deps else "maze-voice-pydeps:/deps")]
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        if proxy:  # a machine whose internet goes through a proxy: pass it, and its CA file if one is set
            cmd += ["--network", "host", "-e", f"HTTPS_PROXY={proxy}", "-e", f"https_proxy={proxy}"]
            ca = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
            if ca and os.path.exists(ca):
                cmd += ["-v", f"{ca}:/ca.crt:ro", "-e", "SSL_CERT_FILE=/ca.crt", "-e", "PIP_CERT=/ca.crt"]
        script = INSIDE.replace("__PIP__", PIP_VERSION).replace("__PACKAGES__", " ".join(PY_PACKAGES))
        print("running Gazebo and the voice pipeline in", IMAGE.split("@")[0], flush=True)
        ran = subprocess.run(cmd + [IMAGE, "bash", "-c", script], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=3600)
        print(ran.stdout.strip()[-3000:], flush=True)
        raw = pathlib.Path(tmp) / "run" / "gazebo_run_raw.json"
        if not raw.exists():
            print(ran.stderr[-3000:])
            for log in ("colcon.log", "launch.log", "recorder.log"):
                p = pathlib.Path(tmp) / log
                if p.exists():
                    print(f"--- {log}\n" + p.read_text("utf-8", "replace")[-2500:])
            print("FAIL no run was recorded")
            return 1
        run = json.loads(raw.read_text(encoding="utf-8"))
        run["tool_versions"] = json.loads((pathlib.Path(tmp) / "versions.json").read_text(encoding="utf-8"))
        run["tool_versions"]["espeak-ng"] = run.pop("espeak_ng_library").split()[0]
        run["image"] = IMAGE
        v = run["tool_versions"]
        day = run["recorded_at"][:10]
        run["banner"] = (
            f"Recording of a real run on {day} (UTC), in Gazebo: ROS 2 Jazzy and Gazebo Sim {v['gz_sim'].split()[-1]} "
            f"(Harmonic) ran headless in the official ROS Docker image. The ROS 2 voice node transcribed each "
            f"phrase offline with PocketSphinx {v['pocketsphinx']}; the phrases were spoken by a speech synthesizer "
            f"(espeak-ng {v['espeak-ng']} library), not by a person. Poses are the robot's odometry from Gazebo.")
        run["short_banner"] = f"Recording of a real run, {day}: Gazebo Harmonic + ROS 2 Jazzy, synthesized voice."
        run["source"] = "gazebo"
        gz_dir = out_site / "gazebo"
        if gz_dir.exists():
            shutil.rmtree(gz_dir)
        gz_dir.mkdir(parents=True)
        for u in run["utterances"]:
            shutil.copy(pathlib.Path(tmp) / "run" / u["audio"], gz_dir / u["audio"])
            u["audio"] = "gazebo/" + u["audio"]
        (out_site / "gazebo_run.json").write_text(json.dumps(run, indent=1), encoding="utf-8")
        (out_site / "gazebo_run.js").write_text("// Written by tools/gazebo_run.py. Do not edit.\nwindow.MAZE_VOICE_GAZEBO_RUN = "
                                                + json.dumps(run, separators=(",", ":")) + ";\n", encoding="utf-8")
        for log in ("launch.log", "recorder.log"):
            shutil.copy(pathlib.Path(tmp) / log, out_site / "gazebo" / log)
    r = run["result"]
    print(f"{r['note']}: {r['correct_transcripts']}/{r['utterances']} phrases heard as said, "
          f"{r['seconds']} simulated s, closest lidar distance {r['closest_wall_m']} m, "
          f"{len(run['trajectory'])} poses logged, wall clock {r['wall_clock_seconds']} s")
    for u in run["utterances"]:
        print(f"  {'ok ' if u['correct'] else 'BAD'} said {u['said']!r:18} heard {u['heard']!r:20} -> {u['command']}")
    return 0 if r["reached_goal"] else 1


if __name__ == "__main__":
    sys.exit(main())
