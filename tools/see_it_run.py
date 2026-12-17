#!/usr/bin/env python3
"""One command that shows the project works. Prints each check; exit 0 means all passed.

    python3 tools/see_it_run.py            the checks below, using the recorded Gazebo run in site/runs/
    python3 tools/see_it_run.py --gazebo   also record a new Gazebo run first (tools/gazebo_run.py, Docker)

Needs: Python 3 with pocketsphinx and pytest (requirements.txt), espeak-ng, ffmpeg and Node. ROS 2 and
Gazebo are not needed here: --gazebo runs them in the official ROS Docker image.
"""
import argparse
import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import urllib.request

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


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
results = []


def check(name):
    def wrap(fn):
        def run():
            try:
                detail = fn()
                results.append((True, name, detail or ""))
            except Exception as e:  # noqa: BLE001
                results.append((False, name, f"{type(e).__name__}: {e}"))
            ok, _, detail = results[-1]
            print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""), flush=True)
        return run
    return wrap


def sh(cmd, **kw):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)


@check("tools installed (espeak-ng, ffmpeg, node, pocketsphinx)")
def tools():
    missing = [t for t in ("espeak-ng", "ffmpeg", "node") if shutil.which(t) is None]
    try:
        import pocketsphinx  # noqa: F401
    except ImportError:
        missing.append("pocketsphinx")
    assert not missing, "missing " + ", ".join(missing)


@check("unit, parity, speech and replay-log tests (pytest)")
def tests():
    r = sh([sys.executable, "-m", "pytest", "-q", "tests"])
    last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
    assert r.returncode == 0, last
    return last


@check("Gazebo world file matches the maze (tools/make_world.py --check)")
def world():
    r = sh([sys.executable, "tools/make_world.py", "--check"])
    assert r.returncode == 0, r.stdout


@check("ROS 2 node files compile")
def ros_compile():
    pkg = os.path.join(ROOT, "ros2_ws", "src", "maze_voice")
    files = [os.path.join(dp, f) for dp, _, fs in os.walk(pkg) for f in fs if f.endswith(".py")]
    for f in files:
        compile(open(f).read(), f, "exec")
    return f"{len(files)} files"


@check("browser JavaScript has no syntax errors (node --check)")
def js_syntax():
    files = ["site/sim.js", "site/draw.js", "site/app.js", "site/replay.js", "site/runs/run.js",
             "site/runs/gazebo_run.js", "tools/shots/render_shots.js", "tools/shots/browser_shots.js"]
    for f in files:
        r = sh(["node", "--check", f])
        assert r.returncode == 0, f + ": " + r.stderr[-200:]
    return f"{len(files)} files"


@check("browser simulator drives the planned route to the goal (Node)")
def js_route():
    r = sh(["node", "-e", "const M=require('./site/sim.js');const m=new M.Maze();"
            "const r=M.run(M.planHome(m,m.start,0,m.goal),m);"
            "console.log(JSON.stringify({g:r.reachedGoal,b:r.bumps,s:r.ticks*M.DT}))"])
    out = json.loads(r.stdout)
    assert out["g"] and out["b"] == 0, out
    return f"goal reached in {out['s']:.2f} simulated s, 0 bumps"


@check("recorded run log: goal reached, labelled as a 2D simulator recording")
def recording():
    run = json.load(open(os.path.join(ROOT, "site", "runs", "run.json")))
    assert run["result"]["reached_goal"]
    assert "not a Gazebo run" in run["banner"]
    r = run["result"]
    return f"{r['correct_transcripts']}/{r['utterances']} transcripts right, recorded {run['recorded_at']}"


@check("recorded Gazebo run log: ROS 2 Jazzy + Gazebo Harmonic, goal reached, labelled as a recording")
def gazebo_recording():
    run = json.load(open(os.path.join(ROOT, "site", "runs", "gazebo_run.json"), encoding="utf-8"))
    r, v = run["result"], run["tool_versions"]
    assert r["reached_goal"] and run["banner"].startswith("Recording of a real run on ") and "Gazebo" in run["banner"]
    return (f"{r['correct_transcripts']}/{r['utterances']} phrases heard right, goal in {r['seconds']} simulated s, "
            f"gz-sim {v['gz_sim']}, recorded {run['recorded_at']}")


@check("site/ served by a plain static server: every page and file loads")
def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=os.path.join(ROOT, "site"))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    try:
        paths = ["", "index.html", "replay.html", "gazebo.html", "style.css", "sim.js", "draw.js", "app.js",
                 "replay.js", "runs/run.js", "runs/utt01.wav", "runs/gazebo_run.js", "runs/gazebo/g01.wav"]
        for p in paths:
            with urllib.request.urlopen(base + p, timeout=10) as resp:
                assert resp.status == 200, p
                body = resp.read()
            if p == "index.html":
                assert b'src="sim.js"' in body and b'href="gazebo.html"' in body
        return f"{len(paths)} URLs returned 200"
    finally:
        srv.shutdown()


@check("screenshots: 5 PNG files at 1280x800")
def shots():
    files = sorted(f for f in os.listdir(os.path.join(ROOT, "shots")) if f.endswith(".png"))
    assert len(files) == 5, files
    for f in files:
        with open(os.path.join(ROOT, "shots", f), "rb") as fh:
            head = fh.read(24)
        w, h = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
        assert (w, h) == (1280, 800), (f, w, h)


@check("new Gazebo run recorded (tools/gazebo_run.py: ROS 2 Jazzy + Gazebo Harmonic in Docker)")
def gazebo_new():
    r = sh([sys.executable, "tools/gazebo_run.py"], timeout=3600)
    lines = [ln for ln in r.stdout.splitlines() if "phrases heard" in ln]
    assert r.returncode == 0, r.stdout[-1500:]
    return lines[-1] if lines else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gazebo", action="store_true", help="record a new Gazebo run first (Docker, a few minutes)")
    if ap.parse_args().gazebo:
        gazebo_new()
    for fn in (tools, tests, world, ros_compile, js_syntax, js_route, recording, gazebo_recording, serve, shots):
        fn()
    passed = sum(ok for ok, _, _ in results)
    print(f"\n{passed}/{len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
