"""Speak a phrase with the espeak-ng library (no espeak-ng program, no ffmpeg) into a 16 kHz WAV.

Used by tools/gazebo_run.py inside the ROS 2 container, which has neither program. The library comes from
the pip package `espeakng-loader` (it ships libespeak-ng 1.52 and its voice data). The voice and speed are
the ones tools/speech.py gives the espeak-ng program (en-us, 140 words per minute); only the resampling to
16 kHz differs: ffmpeg there, a windowed-sinc low-pass and linear interpolation here.

    python3 tools/espeak_lib.py "forward two" out.wav
"""
import ctypes
import sys
import wave

import numpy as np

AUDIO_OUTPUT_SYNCHRONOUS = 2
ESPEAK_RATE = 1
POS_CHARACTER = 1
ESPEAK_CHARS_UTF8 = 1
TARGET_RATE = 16000

_CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)


class Espeak:
    def __init__(self, voice: str = "en-us", speed: int = 140):
        import espeakng_loader
        self.lib = ctypes.CDLL(espeakng_loader.get_library_path())
        self.lib.espeak_Initialize.restype = ctypes.c_int
        self.lib.espeak_Initialize.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
        self.rate = self.lib.espeak_Initialize(AUDIO_OUTPUT_SYNCHRONOUS, 0,
                                               espeakng_loader.get_data_path().encode(), 0)
        if self.rate <= 0:
            raise RuntimeError("espeak_Initialize failed")
        self.lib.espeak_Info.restype = ctypes.c_char_p
        self.version = self.lib.espeak_Info(None).decode()
        self.samples = []
        self._cb = _CALLBACK(self._collect)  # kept on self so it is not garbage-collected
        self.lib.espeak_SetSynthCallback(self._cb)
        if self.lib.espeak_SetVoiceByName(voice.encode()) != 0:
            raise RuntimeError(f"voice {voice} not found")
        self.lib.espeak_SetParameter(ESPEAK_RATE, speed, 0)

    def _collect(self, wav, count, _events):
        if count > 0 and wav:
            self.samples.append(np.ctypeslib.as_array(wav, shape=(count,)).copy())
        return 0

    def pcm(self, text: str) -> np.ndarray:
        """Synthesize at the library's rate (22050 Hz) and return int16 samples at 16 kHz."""
        self.samples = []
        data = text.encode("utf-8")
        self.lib.espeak_Synth(ctypes.c_char_p(data), len(data) + 1, 0, POS_CHARACTER, 0, ESPEAK_CHARS_UTF8, None, None)
        raw = np.concatenate(self.samples).astype(np.float64) if self.samples else np.zeros(0)
        return resample(raw, self.rate, TARGET_RATE)

    def to_wav(self, text: str, path: str) -> float:
        pcm = self.pcm(text)
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(TARGET_RATE)
            w.writeframes(pcm.tobytes())
        return len(pcm) / TARGET_RATE


def resample(x: np.ndarray, src: int, dst: int) -> np.ndarray:
    if len(x) == 0:
        return x.astype(np.int16)
    if dst < src:  # low-pass at 95% of the new Nyquist frequency before dropping samples
        cutoff = 0.95 * (dst / 2) / src
        n = np.arange(-64, 65)
        taps = 2 * cutoff * np.sinc(2 * cutoff * n) * np.hamming(len(n))
        x = np.convolve(x, taps / taps.sum(), mode="same")
    t = np.arange(int(len(x) * dst / src)) * (src / dst)
    y = np.interp(t, np.arange(len(x)), x)
    return np.clip(np.round(y), -32768, 32767).astype(np.int16)


if __name__ == "__main__":
    e = Espeak()
    secs = e.to_wav(sys.argv[1], sys.argv[2])
    print(f"espeak-ng {e.version}: {secs:.2f} s written to {sys.argv[2]}")
