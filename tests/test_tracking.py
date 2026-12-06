import unittest

from assistant.config import TrackingConfig
from assistant.servos import GesturePlayer, MockServoHAL
from assistant.tracking import PanTiltController


def make():
    return PanTiltController(TrackingConfig(), 640, 480)


class TestTracking(unittest.TestCase):
    def test_centred_face_no_movement(self):
        c = make()
        self.assertEqual(c.update((320, 240)), (0.0, 0.0))

    def test_face_right_pans_right(self):
        c = make()
        pan, _ = c.update((620, 240))
        self.assertGreater(pan, 0.0)

    def test_face_below_tilts_down(self):
        c = make()
        _, tilt = c.update((320, 470))
        self.assertLess(tilt, 0.0)  # tilt positive = up

    def test_deadband_ignores_small_error(self):
        c = make()
        self.assertEqual(c.update((326, 244)), (0.0, 0.0))

    def test_no_face_holds_position(self):
        c = make()
        c.update((620, 240))
        held = c.update(None)
        self.assertEqual(held, (c.pan, c.tilt))

    def test_limits_never_exceeded(self):
        c = make()
        for _ in range(500):
            pan, tilt = c.update((640, 480))
        self.assertLessEqual(pan, 75.0)
        self.assertLessEqual(abs(tilt), 30.0)

    def test_step_is_rate_limited(self):
        c = make()
        pan, _ = c.update((640, 240))
        self.assertLessEqual(abs(pan), TrackingConfig().max_step_deg)

    def test_converges_near_face(self):
        # A stationary off-centre face should end up roughly centred in
        # servo terms: repeated updates move pan monotonically towards it.
        c = make()
        pans = [c.update((560, 240))[0] for _ in range(30)]
        self.assertTrue(all(b >= a - 1e-9 for a, b in zip(pans, pans[1:])))
        self.assertGreater(pans[-1], 10.0)

    def test_gesture_shapes_within_limits(self):
        for gesture in (PanTiltController.nod(), PanTiltController.shake(),
                        PanTiltController.scan()):
            for pan, tilt, hold in gesture:
                self.assertLessEqual(abs(pan), 75.0)
                self.assertLessEqual(abs(tilt), 30.0)
                self.assertGreaterEqual(hold, 0.0)

    def test_gesture_player_ends_centred(self):
        hal = MockServoHAL()
        player = GesturePlayer(hal, sleep=lambda s: None)
        player.play(PanTiltController.nod())
        self.assertEqual(hal.log[-1], (0.0, 0.0))
        self.assertGreater(len(hal.log), 3)


if __name__ == "__main__":
    unittest.main()
