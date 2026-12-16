"""Local speech-to-text with a restricted command vocabulary.

Two engines, both free and offline:

- PocketSphinx (pip package `pocketsphinx`, English model included). This is
  the engine that was run and measured for this project.
- Vosk with vosk-model-small-en-us-0.15. The code is here, but the model could
  not be downloaded in the build workspace, so this path has not been run yet.

Both take 16 kHz, 16-bit, mono PCM audio.
"""
import array
import json
import os
import random
import tempfile
import wave

from .commands import jsgf_grammar, vosk_phrases

SAMPLE_RATE = 16000


def add_noise_floor(pcm: bytes, amplitude: int = 40, pad_seconds: float = 0.3, seed: int = 0) -> bytes:
    """Add 0.3 s of quiet before and after, and a very low noise floor (+-40 of 32767).

    Synthesized speech contains stretches of exact digital zero, which a real
    microphone never produces. Measured on the synthesized test set
    (tools/speech_eval.py), this raised PocketSphinx from 76 to about 125 of
    156 phrases right. A fixed seed keeps the result repeatable.
    """
    rnd = random.Random(seed)
    pad = int(SAMPLE_RATE * pad_seconds)
    a = array.array("h", pcm)
    out = array.array("h", (rnd.randint(-amplitude, amplitude) for _ in range(pad)))
    out.extend(max(-32768, min(32767, x + rnd.randint(-amplitude, amplitude))) for x in a)
    out.extend(rnd.randint(-amplitude, amplitude) for _ in range(pad))
    return out.tobytes()


class PocketSphinxRecognizer:
    name = "pocketsphinx"

    def __init__(self, noise_floor: bool = True):
        from pocketsphinx import Decoder  # imported here so the rest works without it
        fd, self._gram = tempfile.mkstemp(suffix=".jsgf")
        with os.fdopen(fd, "w") as f:
            f.write(jsgf_grammar())
        self.noise_floor = noise_floor
        # batch cepstral mean normalisation: each utterance is decoded whole
        self._decoder = Decoder(jsgf=self._gram, cmn="batch", loglevel="FATAL")

    def transcribe_pcm(self, pcm: bytes) -> str:
        if self.noise_floor:
            pcm = add_noise_floor(pcm)
        d = self._decoder
        d.start_utt()
        d.process_raw(pcm, full_utt=True)
        d.end_utt()
        hyp = d.hyp()
        return hyp.hypstr if hyp else ""


class VoskRecognizer:
    name = "vosk"

    def __init__(self, model_dir: str):
        from vosk import KaldiRecognizer, Model, SetLogLevel
        SetLogLevel(-1)
        self._model = Model(model_dir)
        self._grammar = json.dumps(vosk_phrases())
        self._rec_cls = KaldiRecognizer

    def transcribe_pcm(self, pcm: bytes) -> str:
        rec = self._rec_cls(self._model, SAMPLE_RATE, self._grammar)
        rec.AcceptWaveform(pcm)
        text = json.loads(rec.FinalResult()).get("text", "")
        return "" if text == "[unk]" else text.replace("[unk]", "").strip()


def read_wav(path: str) -> bytes:
    with wave.open(path, "rb") as w:
        if w.getframerate() != SAMPLE_RATE or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError(f"{path}: need 16 kHz mono 16-bit WAV")
        return w.readframes(w.getnframes())


def make_recognizer(engine: str = "pocketsphinx", vosk_model: str = None):
    if engine == "vosk":
        if not vosk_model:
            raise ValueError("Vosk needs --vosk-model DIR (vosk-model-small-en-us-0.15)")
        return VoskRecognizer(vosk_model)
    return PocketSphinxRecognizer()
