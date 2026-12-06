"""Servo hardware abstraction.

The tracking controller works in *offset degrees* (0 = head centred).
This module converts offsets to physical servo angles and talks to the
hardware. Two backends:

- MockServoHAL  -- logs every command, used for all off-Pi testing.
- PCA9685ServoHAL -- real driver for the Pi (needs adafruit-circuitpython-pca9685
  / board / busio). Servos are powered from a SEPARATE 5-6V supply with a
  common ground -- never from the Pi's 5V rail (amendment pack, section 3).
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod

from .config import ServoConfig


def offset_to_physical(offset_deg: float) -> float:
    """Head-centre is 90 degrees on a standard 0-180 servo."""
    return 90.0 + offset_deg


def pulse_us_for_angle(angle_deg: float, cfg: ServoConfig) -> float:
    """Linear map of a physical angle to a PWM pulse width in microseconds."""
    frac = (angle_deg - cfg.angle_min) / (cfg.angle_max - cfg.angle_min)
    frac = max(0.0, min(1.0, frac))
    return cfg.min_pulse_us + frac * (cfg.max_pulse_us - cfg.min_pulse_us)


def duty_cycle_for_angle(angle_deg: float, cfg: ServoConfig) -> float:
    """Fraction of the PWM period the pulse is high (PCA9685 takes 0..1)."""
    period_us = 1_000_000.0 / cfg.frequency_hz
    return pulse_us_for_angle(angle_deg, cfg) / period_us


class ServoHAL(ABC):
    @abstractmethod
    def set_pan_tilt(self, pan_offset: float, tilt_offset: float) -> None:
        """Move head to the given pan/tilt offsets in degrees."""

    @abstractmethod
    def centre(self) -> None:
        """Return the head to centre."""


class MockServoHAL(ServoHAL):
    """Records every commanded position so tests can assert on movement."""

    def __init__(self, cfg: ServoConfig | None = None):
        self.cfg = cfg or ServoConfig()
        self.log: list[tuple[float, float]] = []
        self.pan = 0.0
        self.tilt = 0.0

    def set_pan_tilt(self, pan_offset: float, tilt_offset: float) -> None:
        self.pan, self.tilt = pan_offset, tilt_offset
        self.log.append((pan_offset, tilt_offset))

    def centre(self) -> None:
        self.set_pan_tilt(0.0, 0.0)


class PCA9685ServoHAL(ServoHAL):
    """Real PCA9685 backend. Imported lazily so the repo runs without the
    Adafruit libraries (or a Pi) installed."""

    def __init__(self, cfg: ServoConfig | None = None):
        self.cfg = cfg or ServoConfig()
        try:
            import board
            import busio
            from adafruit_pca9685 import PCA9685
        except ImportError as exc:  # pragma: no cover - hardware only
            raise RuntimeError(
                "PCA9685 backend needs a Raspberry Pi with "
                "adafruit-circuitpython-pca9685 installed"
            ) from exc
        i2c = busio.I2C(board.SCL, board.SDA)  # pragma: no cover
        self._pca = PCA9685(i2c)               # pragma: no cover
        self._pca.frequency = self.cfg.frequency_hz  # pragma: no cover

    def _set_channel(self, channel: int, offset_deg: float) -> None:  # pragma: no cover
        duty = duty_cycle_for_angle(offset_to_physical(offset_deg), self.cfg)
        self._pca.channels[channel].duty_cycle = int(duty * 0xFFFF)

    def set_pan_tilt(self, pan_offset: float, tilt_offset: float) -> None:  # pragma: no cover
        self._set_channel(self.cfg.pan_channel, pan_offset)
        self._set_channel(self.cfg.tilt_channel, tilt_offset)

    def centre(self) -> None:  # pragma: no cover
        self.set_pan_tilt(0.0, 0.0)


class GesturePlayer:
    """Plays (pan, tilt, hold_seconds) keyframe sequences through a HAL.

    Sleep is injectable so gesture shapes are unit-testable with no waiting.
    """

    def __init__(self, hal: ServoHAL, sleep=time.sleep):
        self.hal = hal
        self.sleep = sleep

    def play(self, keyframes: list[tuple[float, float, float]]) -> None:
        for pan, tilt, hold in keyframes:
            self.hal.set_pan_tilt(pan, tilt)
            if hold:
                self.sleep(hold)
        self.hal.centre()
