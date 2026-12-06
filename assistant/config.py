"""Central configuration for the AI Desktop Assistant.

All hardware numbers that the group may need to tune on the real build
live here (and in config.json), never scattered through the modules.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class CameraConfig:
    width: int = 640
    height: int = 480


@dataclass
class VisionConfig:
    # OpenCV Zoo model files (downloaded once on the Pi, see RESEARCH.md)
    yunet_model: str = "models/face_detection_yunet_2023mar.onnx"
    sface_model: str = "models/face_recognition_sface_2021dec.onnx"
    score_threshold: float = 0.9      # YuNet, official OpenCV sample value
    nms_threshold: float = 0.3
    top_k: int = 5000
    cosine_threshold: float = 0.363   # SFace same-person threshold (OpenCV sample)
    l2_threshold: float = 1.128


@dataclass
class TrackingConfig:
    kp_pan: float = 30.0        # degrees of pan per unit normalised x-error
    kp_tilt: float = 18.0       # degrees of tilt per unit normalised y-error
    deadband_px: float = 12.0   # ignore errors smaller than this (stability)
    smoothing: float = 0.35     # 0..1, exponential smoothing on the target angle
    max_step_deg: float = 6.0   # max angle change per update (no jerky jumps)
    pan_min: float = -75.0      # software limits from the amendment pack
    pan_max: float = 75.0
    tilt_min: float = -30.0
    tilt_max: float = 30.0


@dataclass
class ServoConfig:
    pan_channel: int = 0        # PCA9685 channels
    tilt_channel: int = 1
    frequency_hz: int = 50      # standard analogue servo PWM rate
    min_pulse_us: int = 500     # MG996R pulse range (microseconds)
    max_pulse_us: int = 2500
    angle_min: float = 0.0      # physical servo travel; centre = 90 deg
    angle_max: float = 180.0


@dataclass
class SpeechConfig:
    vosk_model: str = "models/vosk-model-small-en-us-0.15"
    sample_rate: int = 16000    # Vosk small model expects 16 kHz mono
    espeak_voice: str = "en"
    espeak_rate_wpm: int = 165


@dataclass
class DisplayConfig:
    width: int = 128            # 1.3-inch OLED: 128x64, SH1106 controller
    height: int = 64
    i2c_address: int = 0x3C


@dataclass
class AssistantConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    tracking: TrackingConfig = field(default_factory=TrackingConfig)
    servo: ServoConfig = field(default_factory=ServoConfig)
    speech: SpeechConfig = field(default_factory=SpeechConfig)
    display: DisplayConfig = field(default_factory=DisplayConfig)
    presence_timeout_s: float = 20.0   # no face for this long -> standby
    enrolment_path: str = "data/enrolment.json"

    @classmethod
    def load(cls, path: str | Path) -> "AssistantConfig":
        data = json.loads(Path(path).read_text())
        cfg = cls()
        for section, values in data.items():
            target = getattr(cfg, section, None)
            if target is not None and isinstance(values, dict):
                for k, v in values.items():
                    if hasattr(target, k):
                        setattr(target, k, v)
            elif hasattr(cfg, section):
                setattr(cfg, section, values)
        return cfg

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2))
