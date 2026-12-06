"""Consent-based enrolment store.

Privacy rules baked into the code (from the proposal):
- Enrolling requires an explicit consent flag -- enrol(consent=False)
  raises. There is no silent/auto enrolment path.
- Only embeddings are stored (a list of numbers), never face images.
- Identification returns a name only when the best cosine match clears
  the SFace threshold; otherwise the person stays 'unknown'.
- Anyone can be removed (delete) and the store is a plain local JSON
  file -- no cloud, no database server.
"""
from __future__ import annotations

import json
from pathlib import Path

from .config import VisionConfig
from .vision import cosine_similarity


class EnrolmentStore:
    def __init__(self, path: str | Path, cfg: VisionConfig | None = None):
        self.path = Path(path)
        self.cfg = cfg or VisionConfig()
        self._people: dict[str, list[list[float]]] = {}
        if self.path.exists():
            raw = json.loads(self.path.read_text())
            self._people = {name: [list(map(float, e)) for e in embs]
                            for name, embs in raw.items()}

    # -- enrolment --------------------------------------------------------
    def enrol(self, name: str, embedding: list[float], *, consent: bool) -> None:
        if not consent:
            raise PermissionError(
                "Enrolment requires the person's explicit consent")
        if not name.strip():
            raise ValueError("A name is required to enrol")
        self._people.setdefault(name, []).append(list(map(float, embedding)))
        self._save()

    def delete(self, name: str) -> bool:
        if name in self._people:
            del self._people[name]
            self._save()
            return True
        return False

    def names(self) -> list[str]:
        return sorted(self._people)

    # -- identification ---------------------------------------------------
    def identify(self, embedding: list[float]) -> tuple[str, float] | None:
        """Best match above the cosine threshold, else None (unknown)."""
        best_name, best_score = None, -1.0
        for name, embs in self._people.items():
            for e in embs:
                score = cosine_similarity(embedding, e)
                if score > best_score:
                    best_name, best_score = name, score
        if best_name is not None and best_score >= self.cfg.cosine_threshold:
            return best_name, best_score
        return None

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._people, indent=2))
