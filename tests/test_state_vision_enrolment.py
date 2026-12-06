import tempfile
import time
import unittest
from pathlib import Path

from assistant.enrolment import EnrolmentStore
from assistant.state_machine import State, StateMachine
from assistant.vision import MockVision, cosine_similarity


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class TestStateMachine(unittest.TestCase):
    def test_wake_on_presence(self):
        sm = StateMachine(clock=FakeClock())
        self.assertIs(sm.state, State.STANDBY)
        sm.face_seen()
        self.assertIs(sm.state, State.AWAKE)

    def test_presence_timeout_returns_to_standby(self):
        clock = FakeClock()
        sm = StateMachine(presence_timeout_s=20.0, clock=clock)
        sm.face_seen()
        clock.t = 21.0
        sm.face_lost_tick()
        self.assertIs(sm.state, State.STANDBY)

    def test_full_conversation_cycle(self):
        sm = StateMachine(clock=FakeClock())
        sm.face_seen()
        sm.speech_started(); self.assertIs(sm.state, State.LISTENING)
        sm.speech_ended();   self.assertIs(sm.state, State.THINKING)
        sm.response_ready(); self.assertIs(sm.state, State.SPEAKING)
        sm.speech_done();    self.assertIs(sm.state, State.AWAKE)

    def test_expression_mapping(self):
        sm = StateMachine(clock=FakeClock())
        self.assertEqual(sm.expression, "sleepy")
        sm.face_seen()
        self.assertEqual(sm.expression, "neutral")


class TestEnrolment(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = EnrolmentStore(Path(self.tmp.name) / "enrol.json")
        self.vision = MockVision()

    def tearDown(self):
        self.tmp.cleanup()

    def _emb(self, label):
        self.vision.set_faces([((100, 100), label)])
        det = self.vision.detect(None)[0]
        return self.vision.embed(None, det)

    def test_consent_is_required(self):
        with self.assertRaises(PermissionError):
            self.store.enrol("A", self._emb("A"), consent=False)

    def test_enrolled_person_is_identified(self):
        self.store.enrol("Ahmad", self._emb("Ahmad"), consent=True)
        match = self.store.identify(self._emb("Ahmad"))
        self.assertIsNotNone(match)
        self.assertEqual(match[0], "Ahmad")
        self.assertGreaterEqual(match[1], 0.363)

    def test_unknown_person_is_not_identified(self):
        self.store.enrol("Ahmad", self._emb("Ahmad"), consent=True)
        self.assertIsNone(self.store.identify(self._emb("Stranger")))

    def test_persistence_and_delete(self):
        self.store.enrol("Ahmad", self._emb("Ahmad"), consent=True)
        reloaded = EnrolmentStore(Path(self.tmp.name) / "enrol.json")
        self.assertEqual(reloaded.names(), ["Ahmad"])
        self.assertTrue(reloaded.delete("Ahmad"))
        self.assertEqual(reloaded.names(), [])

    def test_cosine_basics(self):
        self.assertAlmostEqual(cosine_similarity([1, 0], [1, 0]), 1.0)
        self.assertAlmostEqual(cosine_similarity([1, 0], [0, 1]), 0.0)


if __name__ == "__main__":
    unittest.main()
