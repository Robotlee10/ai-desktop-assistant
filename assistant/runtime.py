"""Autonomous runtime: switch it on and it runs itself.

The loop, continuously:
  1. grab a frame from the frame source (webcam on a PC, Pi camera on
     the Pi, a scripted mock in tests),
  2. detect faces; when one appears the assistant wakes, the head
     tracks it, and if the face is enrolled the assistant greets the
     person BY NAME (once per visit); an unknown face gets a generic
     greeting and is never identified,
  3. listen (microphone via Vosk, or keyboard on a PC) whenever speech
     is available -- questions go to the offline Brain, the reply is
     spoken, with a nod or a head-shake to match,
  4. when the person leaves, presence times out and the assistant
     returns to standby and its slow scan.

Frame sources and speech backends are injected, so this exact loop is
what runs on the PC today and on the Pi later.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod

from .app import Assistant
from .brain import Brain
from .state_machine import State
from .tracking import PanTiltController


class FrameSource(ABC):
    @abstractmethod
    def read(self):
        """Return a frame, or None when no frame is available."""

    def close(self) -> None:
        pass


class MockFrameSource(FrameSource):
    """Scripted frames for tests/demos: a list of face layouts."""

    def __init__(self, script: list[list], vision):
        self._script = list(script)
        self._vision = vision

    def read(self):
        if not self._script:
            # Script finished: the scene stays as it was last set (usually
            # empty) and the assistant idles in standby until stopped --
            # a frame source running dry must never switch it off.
            return "idle"
        faces = self._script.pop(0)
        self._vision.set_faces(faces)
        return "frame"


class WebcamFrameSource(FrameSource):  # pragma: no cover - needs a camera
    def __init__(self, index: int = 0):
        import cv2
        self._cv2 = cv2
        self._cap = cv2.VideoCapture(index)
        if not self._cap.isOpened():
            raise RuntimeError(f"No camera at index {index}")

    def read(self):
        ok, frame = self._cap.read()
        return frame if ok else None

    def close(self) -> None:
        self._cap.release()


class Runtime:
    def __init__(self, assistant: Assistant, source: FrameSource,
                 brain: Brain | None = None, sleep=lambda s: None):
        self.bot = assistant
        self.source = source
        self.brain = brain or Brain()
        self._sleep = sleep
        self.current_user: str | None = None
        self._unknown_greeted = False
        self.events: list[str] = []

    # -- one tick ---------------------------------------------------------
    def tick(self) -> State:
        frame = self.source.read()
        if frame is None:
            return self.bot.sm.state
        before = set(self.bot.greeted)
        state = self.bot.step(frame)
        new = self.bot.greeted - before
        if new:
            self.current_user = sorted(new)[-1]
        if state is State.AWAKE and not self.bot.greeted and not self._unknown_greeted:
            if "unknown-face" in self.bot.log:
                self._unknown_greeted = True
                self.bot.speak("Hello. I do not know you yet, "
                               "but I can still help.")
        if state is State.STANDBY:
            self.current_user = None
            self._unknown_greeted = False
        self._handle_speech()
        return state

    def _handle_speech(self) -> None:
        poll = getattr(self.bot.speech_in, "poll", None)
        heard = poll() if poll else None
        if not heard:
            return
        self.bot.sm.speech_started()
        self.events.append(f"heard:{heard}")
        reply, gesture = self.brain.respond(heard, self.current_user)
        self.bot.sm.speech_ended()
        if gesture == "nod":
            self.bot.gestures.play(PanTiltController.nod())
        elif gesture == "shake":
            self.bot.gestures.play(PanTiltController.shake())
        self.bot.speak(reply)
        self.events.append(f"said:{reply}")

    # -- main loop ----------------------------------------------------------
    def run(self, ticks: int | None = None, tick_seconds: float = 0.05) -> None:
        n = 0
        try:
            while ticks is None or n < ticks:
                self.tick()
                n += 1
                self._sleep(tick_seconds)
        except KeyboardInterrupt:  # pragma: no cover
            pass
        finally:
            self.source.close()
