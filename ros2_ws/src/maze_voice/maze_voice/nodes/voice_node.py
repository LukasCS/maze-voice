"""ROS 2 node: microphone in, recognised phrase out on voice_text.

Parameters
  engine      "pocketsphinx" (default) or "vosk"
  vosk_model  folder of vosk-model-small-en-us-0.15 when engine is vosk
  wav_files   list of 16 kHz mono WAV paths to play instead of the microphone
  wav_inbox   folder to watch instead of the microphone: every new *.wav dropped in it is
              transcribed once, in name order (write to a temporary name, then rename, so a
              half-written file is never read)
  threshold   RMS level that counts as speech (default 500)

The microphone is read with the `sounddevice` package. An utterance starts when
the level goes over the threshold and ends after 0.6 s of quiet.
"""
import array
import math
import os
import queue

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from maze_voice.stt import SAMPLE_RATE, make_recognizer, read_wav

BLOCK = 1600  # 0.1 s of audio


def rms(pcm: bytes) -> float:
    a = array.array("h", pcm)
    return math.sqrt(sum(s * s for s in a) / max(1, len(a)))


class VoiceNode(Node):
    def __init__(self):
        super().__init__("maze_voice_listener")
        engine = self.declare_parameter("engine", "pocketsphinx").value
        vosk_model = self.declare_parameter("vosk_model", "").value
        self.wav_files = list(self.declare_parameter("wav_files", [""]).value)
        self.wav_inbox = self.declare_parameter("wav_inbox", "").value
        self.threshold = float(self.declare_parameter("threshold", 500.0).value)
        self.recognizer = make_recognizer(engine, vosk_model or None)
        self.pub = self.create_publisher(String, "voice_text", 10)
        self.get_logger().info(f"speech engine: {self.recognizer.name}")
        self.audio = queue.Queue()
        self.stream = None
        if self.wav_inbox:
            self.seen = set()
            self.get_logger().info(f"listening to WAV files dropped in {self.wav_inbox}")
            self.create_timer(0.1, self.check_inbox)
        elif any(self.wav_files):
            self.create_timer(3.0, self.play_next_wav)
        else:
            import sounddevice
            self.stream = sounddevice.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK,
                                                     channels=1, dtype="int16",
                                                     callback=lambda d, *_: self.audio.put(bytes(d)))
            self.stream.start()
            self.speech = bytearray()
            self.quiet = 0
            self.create_timer(0.05, self.drain_microphone)

    def publish_text(self, text: str):
        if text:
            self.get_logger().info(f"heard: {text}")
            self.pub.publish(String(data=text))

    def play_next_wav(self):
        files = [f for f in self.wav_files if f]
        if not files:
            return
        path = files[0]
        self.wav_files.remove(path)
        self.publish_text(self.recognizer.transcribe_pcm(read_wav(path)))

    def check_inbox(self):
        try:
            names = sorted(n for n in os.listdir(self.wav_inbox) if n.endswith(".wav") and n not in self.seen)
        except FileNotFoundError:
            return
        for name in names:
            self.seen.add(name)
            text = self.recognizer.transcribe_pcm(read_wav(os.path.join(self.wav_inbox, name)))
            self.get_logger().info(f"{name}: {text!r}")
            # published even when empty, so a listener knows this file was heard as nothing
            self.pub.publish(String(data=text))

    def drain_microphone(self):
        while not self.audio.empty():
            block = self.audio.get()
            loud = rms(block) > self.threshold
            if loud or self.speech:
                self.speech.extend(block)
                self.quiet = 0 if loud else self.quiet + 1
            if self.speech and self.quiet >= 6:
                self.publish_text(self.recognizer.transcribe_pcm(bytes(self.speech)))
                self.speech.clear()
                self.quiet = 0


def main():
    rclpy.init()
    node = VoiceNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node.stream is not None:
            node.stream.stop()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
