"""Assistant state machine.

States and the OLED expression / behaviour each one drives:

    STANDBY   -- asleep, slow head scan; wakes on face presence
    AWAKE     -- face present, greeting / idle attention, tracking on
    LISTENING -- user is speaking (wake word or push-to-talk)
    THINKING  -- speech captured, formulating a reply
    SPEAKING  -- TTS playing the reply; then back to AWAKE

Presence timeout: if no face is seen for `presence_timeout_s` while
AWAKE, the assistant returns to STANDBY.
"""
from __future__ import annotations

import enum
import time


class State(enum.Enum):
    STANDBY = "standby"
    AWAKE = "awake"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


# OLED expression name per state (see expressions.py)
STATE_EXPRESSIONS = {
    State.STANDBY: "sleepy",
    State.AWAKE: "neutral",
    State.LISTENING: "happy",
    State.THINKING: "thinking",
    State.SPEAKING: "speaking",
}


class StateMachine:
    def __init__(self, presence_timeout_s: float = 20.0, clock=time.monotonic):
        self.state = State.STANDBY
        self.presence_timeout_s = presence_timeout_s
        self._clock = clock
        self._last_face_at: float | None = None
        self.history: list[tuple[State, float]] = [(State.STANDBY, self._clock())]

    def _go(self, new: State) -> State:
        if new is not self.state:
            self.state = new
            self.history.append((new, self._clock()))
        return self.state

    # -- events ---------------------------------------------------------
    def face_seen(self) -> State:
        self._last_face_at = self._clock()
        if self.state is State.STANDBY:
            return self._go(State.AWAKE)
        return self.state

    def face_lost_tick(self) -> State:
        """Call every loop iteration; drops AWAKE -> STANDBY on timeout."""
        if (self.state is State.AWAKE and self._last_face_at is not None
                and self._clock() - self._last_face_at > self.presence_timeout_s):
            return self._go(State.STANDBY)
        return self.state

    def speech_started(self) -> State:
        if self.state in (State.AWAKE, State.LISTENING):
            return self._go(State.LISTENING)
        return self.state

    def speech_ended(self) -> State:
        if self.state is State.LISTENING:
            return self._go(State.THINKING)
        return self.state

    def response_ready(self) -> State:
        if self.state is State.THINKING:
            return self._go(State.SPEAKING)
        return self.state

    def speech_done(self) -> State:
        if self.state is State.SPEAKING:
            return self._go(State.AWAKE)
        return self.state

    @property
    def expression(self) -> str:
        return STATE_EXPRESSIONS[self.state]
