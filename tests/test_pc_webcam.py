import tempfile
import unittest
from pathlib import Path

from assistant.config import AssistantConfig
from assistant.enrolment import EnrolmentStore
from assistant.servos import MockServoHAL
from assistant.tracking import PanTiltController
from assistant.vision import MockVision
from pc_webcam_test import process_frame


class TestProcessFrame(unittest.TestCase):
    def setUp(self):
        self.cfg = AssistantConfig()
        self.tmp = tempfile.TemporaryDirectory()
        self.store = EnrolmentStore(Path(self.tmp.name) / "e.json")
        self.vision = MockVision()
        self.tracker = PanTiltController(self.cfg.tracking, 640, 480)
        self.hal = MockServoHAL(self.cfg.servo)

    def tearDown(self):
        self.tmp.cleanup()

    def test_no_face(self):
        self.vision.set_faces([])
        info = process_frame(self.vision, self.tracker, self.hal, self.store, None)
        self.assertEqual(info["faces"], 0)
        self.assertIsNone(info["identity"])

    def test_face_tracks_and_unknown_identity(self):
        self.vision.set_faces([((560, 240), "Stranger")])
        info = process_frame(self.vision, self.tracker, self.hal, self.store, None)
        self.assertEqual(info["faces"], 1)
        self.assertGreater(info["pan"], 0.0)
        self.assertEqual(info["identity"], "unknown")

    def test_enrolled_face_is_named(self):
        self.vision.set_faces([((320, 240), "Ahmad")])
        det = self.vision.detect(None)[0]
        self.store.enrol("Ahmad", self.vision.embed(None, det), consent=True)
        info = process_frame(self.vision, self.tracker, self.hal, self.store, None)
        self.assertEqual(info["identity"], "Ahmad")


if __name__ == "__main__":
    unittest.main()
