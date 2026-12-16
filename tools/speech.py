"""Shared helpers for the tools: synthesize a phrase with espeak-ng and transcribe it."""
import os
import shutil
import subprocess
import sys
import tempfile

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
sys.path.insert(0, os.path.join(ROOT, "ros2_ws", "src", "maze_voice"))


def have_tools():
    missing = [t for t in ("espeak-ng", "ffmpeg") if shutil.which(t) is None]
    try:
        import pocketsphinx  # noqa: F401
    except ImportError:
        missing.append("pocketsphinx (pip)")
    return missing


def synthesize(phrase: str, out_wav: str, voice: str = "en-us", speed: int = 140):
    """espeak-ng -> 16 kHz mono 16-bit WAV."""
    with tempfile.TemporaryDirectory() as d:
        raw = os.path.join(d, "raw.wav")
        subprocess.run(["espeak-ng", "-v", voice, "-s", str(speed), "-w", raw, phrase], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-ar", "16000", "-ac", "1",
                        "-sample_fmt", "s16", out_wav], check=True)


def tool_versions():
    import pocketsphinx
    from importlib.metadata import version
    esp = subprocess.run(["espeak-ng", "--version"], capture_output=True, text=True).stdout.split()
    return {
        "pocketsphinx": version("pocketsphinx"),
        "espeak-ng": esp[3] if len(esp) > 3 else "unknown",
        "python": sys.version.split()[0],
        "pocketsphinx_model": "en-us (bundled with the pip package, " + os.path.basename(pocketsphinx.get_model_path()) + ")",
    }
