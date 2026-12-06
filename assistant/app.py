"""Integration: wires vision -> tracking -> servos, state machine,
expressions and speech into one assistant loop.

Everything is dependency-injected, so the whole loop runs in simulation
with mocks (this file's `build_simulated`) exactly as it will run on the
Pi with real backends (`build_on_pi`, hardware permitting).
"""
from __future__ import annotations

from .config import AssistantConfig
from .display import Display, MockDisplay
from .enrolment import EnrolmentStore
from .servos import GesturePlayer, MockServoHAL, ServoHAL
from .speech import SpeechIn, SpeechOut, StubSpeechIn, StubSpeechOut
from .state_machine import State, StateMachine
from .tracking import PanTiltController
from .vision import MockVision, VisionBackend


class Assistant:
    RECHECK_FRAMES = 90  # frames of presence between SFace re-identifications

    def __init__(self, cfg: AssistantConfig, vision: VisionBackend,
                 servos: ServoHAL, display: Display,
                 speech_in: SpeechIn, speech_out: SpeechOut,
                 store: EnrolmentStore):
        self.cfg = cfg
        self.vision = vision
        self.servos = servos
        self.gestures = GesturePlayer(servos, sleep=lambda s: None)
        self.display = display
        self.speech_in = speech_in
        self.speech_out = speech_out
        self.store = store
        self.tracker = PanTiltController(cfg.tracking, cfg.camera.width,
                                         cfg.camera.height)
        self.sm = StateMachine(cfg.presence_timeout_s)
        self.greeted: set[str] = set()
        self.log: list[str] = []
        # Pi 4 optimisation: SFace embedding is the expensive step, so
        # identification runs once per RECHECK_FRAMES frames of presence,
        # not per frame. Detection + tracking (cheap YuNet) run per frame.
        self._frames_since_check = self.RECHECK_FRAMES  # first face checks at once

    def step(self, frame=None) -> State:
        """One loop iteration: sense, track, update state, draw face."""
        detections = self.vision.detect(frame)
        if detections:
            self.sm.face_seen()
            primary = max(detections, key=lambda d: d.confidence)
            pan, tilt = self.tracker.update(primary.centre)
            self.servos.set_pan_tilt(pan, tilt)
            self._maybe_greet(frame, primary)
        else:
            self._frames_since_check = self.RECHECK_FRAMES  # check next face at once
            self.sm.face_lost_tick()
            if self.sm.state is State.STANDBY:
                # slow scan while nobody is there
                pass
        self.display.show(self.sm.expression)
        return self.sm.state

    def _maybe_greet(self, frame, detection) -> None:
        self._frames_since_check += 1
        if self._frames_since_check < self.RECHECK_FRAMES:
            return
        self._frames_since_check = 0
        embedding = self.vision.embed(frame, detection)
        match = self.store.identify(embedding)
        if match:
            name, _score = match
            if name not in self.greeted:
                self.greeted.add(name)
                self.speak(f"Hello {name}, good to see you.")
                self.log.append(f"greeted:{name}")
        else:
            self.log.append("unknown-face")  # detected, never identified

    def converse_once(self) -> str:
        """One scripted exchange: listen -> think -> speak."""
        self.sm.speech_started()
        heard = self.speech_in.listen()
        self.sm.speech_ended()
        reply = self._reply_to(heard)
        self.speak(reply)
        return reply

    def _reply_to(self, heard: str) -> str:
        text = (heard or "").strip().lower()
        if not text:
            self.gestures.play(PanTiltController.shake())
            return "I did not catch that."
        if "your name" in text:
            return "I am your desktop assistant, built by the group."
        if "time" in text:
            return "I will read the clock on the Pi build."
        self.gestures.play(PanTiltController.nod())
        return f"You said: {heard}"

    def speak(self, text: str) -> None:
        was = self.sm.state
        if was in (State.AWAKE, State.THINKING):
            if was is State.AWAKE:
                self.sm.speech_started(); self.sm.speech_ended()
            self.sm.response_ready()
        self.display.show("speaking")
        self.speech_out.say(text)
        if self.sm.state is State.SPEAKING:
            self.sm.speech_done()


def build_simulated(cfg: AssistantConfig | None = None) -> Assistant:
    cfg = cfg or AssistantConfig()
    return Assistant(cfg, MockVision(), MockServoHAL(cfg.servo),
                     MockDisplay(), StubSpeechIn(), StubSpeechOut(),
                     EnrolmentStore(cfg.enrolment_path))
