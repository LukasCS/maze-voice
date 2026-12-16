"""Offline speech-to-text on synthesized commands (needs espeak-ng, ffmpeg, pocketsphinx)."""
import os
import tempfile

import pytest

from speech import have_tools, synthesize

pytestmark = pytest.mark.skipif(bool(have_tools()), reason="espeak-ng, ffmpeg or pocketsphinx missing")


@pytest.fixture(scope="module")
def rec():
    from maze_voice.stt import PocketSphinxRecognizer
    return PocketSphinxRecognizer()


@pytest.mark.parametrize("phrase", ["forward two", "turn left", "turn right", "stop", "go home", "back three"])
def test_us_voice_commands(rec, phrase):
    from maze_voice.commands import parse
    from maze_voice.stt import read_wav
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "x.wav")
        synthesize(phrase, wav, "en-us", 150)
        heard = rec.transcribe_pcm(read_wav(wav))
    assert parse(heard) == parse(phrase), heard


def test_silence_gives_no_command(rec):
    from maze_voice.commands import parse
    heard = rec.transcribe_pcm(b"\x00\x00" * 16000)
    assert parse(heard) is None


def test_rejects_wrong_wav_format():
    import wave
    from maze_voice.stt import read_wav
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.wav")
        with wave.open(p, "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100); w.writeframes(b"\x00" * 400)
        with pytest.raises(ValueError):
            read_wav(p)
