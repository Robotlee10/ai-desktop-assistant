"""Pan-tilt face-tracking controller -- the supervisor-critical piece.

Closed loop (amendment pack, section 3):
    face centre in image -> pixel error from image centre ->
    proportional control -> smoothed, rate-limited, angle-limited
    servo offsets -> ServoHAL.

Everything here is pure Python and unit-tested off-hardware. Gesture
keyframe sequences (nod / shake / scan) are also defined here as data,
so their shapes can be tested without moving (or owning) a servo.
"""
from __future__ import annotations

from .config import TrackingConfig


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


class PanTiltController:
    def __init__(self, cfg: TrackingConfig | None = None,
                 frame_width: int = 640, frame_height: int = 480):
        self.cfg = cfg or TrackingConfig()
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.pan = 0.0    # current offsets in degrees, 0 = centred
        self.tilt = 0.0

    # -- core loop ------------------------------------------------------
    def update(self, face_centre: tuple[float, float] | None) -> tuple[float, float]:
        """One control step. Pass the detected face centre in pixels, or
        None when no face is visible (head holds position). Returns the
        new (pan, tilt) offsets in degrees."""
        if face_centre is None:
            return self.pan, self.tilt

        cx, cy = face_centre
        err_x = cx - self.frame_width / 2.0    # +ve: face is right of centre
        err_y = cy - self.frame_height / 2.0   # +ve: face is below centre
        cfg = self.cfg

        if abs(err_x) < cfg.deadband_px:
            err_x = 0.0
        if abs(err_y) < cfg.deadband_px:
            err_y = 0.0

        # Normalised error in [-1, 1]; pan turns *towards* the face,
        # tilt is positive-up so a face below centre tilts the head down.
        target_pan = _clamp(self.pan + cfg.kp_pan * (err_x / (self.frame_width / 2.0)),
                            cfg.pan_min, cfg.pan_max)
        target_tilt = _clamp(self.tilt - cfg.kp_tilt * (err_y / (self.frame_height / 2.0)),
                             cfg.tilt_min, cfg.tilt_max)

        self.pan = self._approach(self.pan, target_pan)
        self.tilt = self._approach(self.tilt, target_tilt)
        return self.pan, self.tilt

    def _approach(self, current: float, target: float) -> float:
        """Exponential smoothing + per-step rate limit."""
        smoothed = current + self.cfg.smoothing * (target - current)
        step = _clamp(smoothed - current,
                      -self.cfg.max_step_deg, self.cfg.max_step_deg)
        return current + step

    def centre(self) -> tuple[float, float]:
        self.pan = self.tilt = 0.0
        return self.pan, self.tilt

    # -- gestures (keyframes: pan, tilt, hold_seconds) -------------------
    @staticmethod
    def nod() -> list[tuple[float, float, float]]:
        """Agree / confirm: two gentle down-up tilts."""
        return [(0.0, -10.0, 0.25), (0.0, 4.0, 0.2),
                (0.0, -10.0, 0.25), (0.0, 0.0, 0.2)]

    @staticmethod
    def shake() -> list[tuple[float, float, float]]:
        """Didn't understand / no: two left-right pans."""
        return [(-14.0, 0.0, 0.22), (14.0, 0.0, 0.22),
                (-14.0, 0.0, 0.22), (0.0, 0.0, 0.2)]

    @staticmethod
    def scan() -> list[tuple[float, float, float]]:
        """Standby scan: slow sweep looking for a face."""
        return [(-40.0, 0.0, 0.8), (0.0, 0.0, 0.5),
                (40.0, 0.0, 0.8), (0.0, 0.0, 0.5)]
