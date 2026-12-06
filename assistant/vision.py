"""Face detection / recognition backends behind one interface.

- MockVision   -- scripted synthetic faces, for all off-Pi development.
- OpenCVVision -- real YuNet (detection) + SFace (128-d embeddings) on
  the Pi, using cv2.FaceDetectorYN / cv2.FaceRecognizerSF. Lazy import:
  the rest of the repo runs with no OpenCV installed.

Design rule (from the proposal): detection is always on, recognition is
consent-based -- a face is only ever *identified* by matching against
embeddings a person explicitly enrolled. Unknown faces are reported as
detections with no identity.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from .config import VisionConfig


@dataclass
class Detection:
    x: float
    y: float
    w: float
    h: float
    confidence: float = 1.0
    landmarks: list[tuple[float, float]] = field(default_factory=list)

    @property
    def centre(self) -> tuple[float, float]:
        return (self.x + self.w / 2.0, self.y + self.h / 2.0)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class VisionBackend(ABC):
    @abstractmethod
    def detect(self, frame) -> list[Detection]:
        """All faces in a frame (frame is backend-defined; mocks ignore it)."""

    @abstractmethod
    def embed(self, frame, detection: Detection) -> list[float]:
        """Embedding vector for one detected face."""


class MockVision(VisionBackend):
    """Scripted faces. Each scripted face has a fixed synthetic 'identity
    vector' so enrolment/identification logic is fully testable: the same
    label always yields a near-identical embedding, different labels are
    far apart."""

    def __init__(self):
        self._faces: list[tuple[Detection, str]] = []

    def set_faces(self, faces: list[tuple[tuple[float, float], str]]) -> None:
        """faces: list of ((centre_x, centre_y), identity_label)."""
        self._faces = []
        for (cx, cy), label in faces:
            det = Detection(x=cx - 40, y=cy - 40, w=80, h=80, confidence=0.99)
            self._faces.append((det, label))

    def detect(self, frame=None) -> list[Detection]:
        return [det for det, _ in self._faces]

    def embed(self, frame, detection: Detection) -> list[float]:
        for det, label in self._faces:
            if det is detection or det.centre == detection.centre:
                return self._embedding_for(label)
        return [0.0] * 128

    @staticmethod
    def _embedding_for(label: str) -> list[float]:
        # Deterministic pseudo-embedding: a stable hash spreads energy
        # over a few dimensions; identical labels -> cosine 1.0.
        vec = [0.0] * 128
        h = abs(hash(label)) if False else sum((i + 1) * ord(c) for i, c in enumerate(label))
        for k in range(4):
            vec[(h >> (k * 5)) % 128] += 1.0 - 0.15 * k
        return vec


class OpenCVVision(VisionBackend):  # pragma: no cover - needs Pi + models
    def __init__(self, cfg: VisionConfig | None = None):
        self.cfg = cfg or VisionConfig()
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError(
                "OpenCVVision needs opencv-contrib-python on the Pi"
            ) from exc
        self._cv2 = cv2
        self._detector = cv2.FaceDetectorYN.create(
            self.cfg.yunet_model, "", (320, 320),
            self.cfg.score_threshold, self.cfg.nms_threshold, self.cfg.top_k)
        self._recogniser = cv2.FaceRecognizerSF.create(self.cfg.sface_model, "")

    def detect(self, frame) -> list[Detection]:
        h, w = frame.shape[:2]
        self._detector.setInputSize((w, h))
        _, faces = self._detector.detect(frame)
        out: list[Detection] = []
        if faces is None:
            return out
        for f in faces:
            landmarks = [(float(f[4 + 2 * i]), float(f[5 + 2 * i])) for i in range(5)]
            out.append(Detection(x=float(f[0]), y=float(f[1]),
                                 w=float(f[2]), h=float(f[3]),
                                 confidence=float(f[14]), landmarks=landmarks))
        return out

    def embed(self, frame, detection: Detection) -> list[float]:
        import numpy as np
        row = [detection.x, detection.y, detection.w, detection.h]
        for (lx, ly) in (detection.landmarks or [(0, 0)] * 5):
            row += [lx, ly]
        row.append(detection.confidence)
        face_mat = np.array([row], dtype=np.float32)
        aligned = self._recogniser.alignCrop(frame, face_mat)
        feat = self._recogniser.feature(aligned)
        return [float(v) for v in feat.flatten()]
