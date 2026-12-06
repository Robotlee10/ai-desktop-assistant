"""Speech interfaces: stubs for development, real engines on the Pi.

- SpeechIn  -- Vosk (offline, vosk-model-small-en-us-0.15, 16 kHz mono)
               behind VoskSpeechIn; StubSpeechIn replays queued phrases.
- SpeechOut -- eSpeak NG via subprocess behind EspeakSpeechOut;
               StubSpeechOut records what it was asked to say.
"""
from __future__ import annotations

import subprocess
from abc import ABC, abstractmethod

from .config import SpeechConfig


class SpeechIn(ABC):
    @abstractmethod
    def listen(self) -> str:
        """Block until one utterance is recognised; return its text."""


class SpeechOut(ABC):
    @abstractmethod
    def say(self, text: str) -> None:
        """Speak the text (blocking)."""


class KeyboardSpeechIn(SpeechIn):
    """Type-to-talk input for PCs/servers with no microphone or Vosk
    model. `poll()` is non-blocking (select on stdin) so the vision
    loop keeps running while you type; `listen()` blocks."""

    def __init__(self, stream=None):
        import sys
        self._stream = stream or sys.stdin

    def poll(self) -> str | None:
        import select
        try:
            ready, _, _ = select.select([self._stream], [], [], 0)
        except (ValueError, OSError):
            return None
        if not ready:
            return None
        line = self._stream.readline()
        return line.strip() if line else None

    def listen(self) -> str:
        try:
            return input("> ").strip()
        except EOFError:
            return ""


class StubSpeechIn(SpeechIn):
    def __init__(self, phrases: list[str] | None = None):
        self._phrases = list(phrases or [])

    def push(self, phrase: str) -> None:
        self._phrases.append(phrase)

    def poll(self) -> str | None:
        return self._phrases.pop(0) if self._phrases else None

    def listen(self) -> str:
        return self._phrases.pop(0) if self._phrases else ""


class StubSpeechOut(SpeechOut):
    def __init__(self):
        self.said: list[str] = []

    def say(self, text: str) -> None:
        self.said.append(text)


class EspeakSpeechOut(SpeechOut):
    """eSpeak NG: tiny, robotic, always available -- the project's TTS."""

    def __init__(self, cfg: SpeechConfig | None = None, runner=subprocess.run):
        self.cfg = cfg or SpeechConfig()
        self._runner = runner

    def command_for(self, text: str) -> list[str]:
        return ["espeak-ng", "-v", self.cfg.espeak_voice,
                "-s", str(self.cfg.espeak_rate_wpm), text]

    def say(self, text: str) -> None:  # pragma: no cover - needs the binary
        self._runner(self.command_for(text), check=False)


class VoskSpeechIn(SpeechIn):  # pragma: no cover - needs model + mic on Pi
    def __init__(self, cfg: SpeechConfig | None = None):
        self.cfg = cfg or SpeechConfig()
        try:
            import vosk
            import sounddevice as sd
        except ImportError as exc:
            raise RuntimeError(
                "Vosk backend needs `vosk` and `sounddevice` on the Pi") from exc
        self._sd = sd
        self._model = vosk.Model(self.cfg.vosk_model)
        self._recogniser = vosk.KaldiRecognizer(self._model, self.cfg.sample_rate)

    def listen(self) -> str:
        import json
        with self._sd.RawInputStream(samplerate=self.cfg.sample_rate,
                                     blocksize=8000, dtype="int16",
                                     channels=1) as stream:
            while True:
                data, _ = stream.read(4000)
                if self._recogniser.AcceptWaveform(bytes(data)):
                    return json.loads(self._recogniser.Result()).get("text", "")
