#!/usr/bin/env python3
"""Measure how often PocketSphinx turns a spoken command into the right command.

Every phrase in the command grammar is spoken by espeak-ng in 2 English voices
at 3 speeds (6 versions each), transcribed offline, parsed, and compared with
the command that was meant. The audio is synthesized, not a human voice, so the
number says how well the grammar and decoder separate the commands; it is not
a measure for real people in a real room.

    python3 tools/speech_eval.py            # print a summary
    python3 tools/speech_eval.py --json     # machine-readable
    python3 tools/speech_eval.py --no-noise-floor   # without the noise floor step in stt.py
"""
import json
import os
import statistics
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from speech import have_tools, synthesize  # noqa: E402

from maze_voice.commands import parse  # noqa: E402
from maze_voice.stt import PocketSphinxRecognizer, read_wav  # noqa: E402

NUMS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
PHRASES = ([f"forward {n}" for n in NUMS] + [f"back {n}" for n in NUMS]
           + ["forward", "back", "turn left", "turn right", "left", "right", "stop", "go home"])
VOICES = ["en-us", "en-gb"]
SPEEDS = [120, 150, 180]


def evaluate(noise_floor=True):
    rec = PocketSphinxRecognizer(noise_floor=noise_floor)
    results, times = [], []
    with tempfile.TemporaryDirectory() as d:
        for voice in VOICES:
            for speed in SPEEDS:
                for p in PHRASES:
                    wav = os.path.join(d, "x.wav")
                    synthesize(p, wav, voice=voice, speed=speed)
                    pcm = read_wav(wav)
                    t0 = time.perf_counter()
                    heard = rec.transcribe_pcm(pcm)
                    times.append((time.perf_counter() - t0) * 1000)
                    ok = parse(heard) == parse(p)
                    results.append({"voice": voice, "speed": speed, "said": p, "heard": heard, "ok": ok})
    correct = sum(r["ok"] for r in results)
    wrong = [r for r in results if not r["ok"]]
    return {
        "phrases": len(PHRASES), "versions_each": len(VOICES) * len(SPEEDS),
        "total": len(results), "correct": correct, "accuracy_percent": round(100 * correct / len(results), 1),
        "median_recognition_ms": round(statistics.median(times), 1),
        "max_recognition_ms": round(max(times), 1),
        "by_voice": {v: f"{sum(r['ok'] for r in results if r['voice'] == v)}/{sum(1 for r in results if r['voice'] == v)}"
                     for v in VOICES},
        "errors": wrong,
    }


def main():
    missing = have_tools()
    if missing:
        sys.exit("missing: " + ", ".join(missing))
    r = evaluate(noise_floor="--no-noise-floor" not in sys.argv)
    if "--json" in sys.argv:
        print(json.dumps(r))
        return
    print(f"{r['correct']}/{r['total']} correct ({r['accuracy_percent']}%), "
          f"{r['phrases']} phrases x {r['versions_each']} voice/speed versions, "
          f"median {r['median_recognition_ms']} ms per phrase")
    print("by voice: " + ", ".join(f"{v} {n}" for v, n in r["by_voice"].items()))
    for e in r["errors"]:
        print(f"  {e['voice']} {e['speed']} wpm: said {e['said']!r} heard {e['heard']!r}")


if __name__ == "__main__":
    main()
