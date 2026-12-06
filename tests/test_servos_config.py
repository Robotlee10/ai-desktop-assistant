import json
import tempfile
import unittest
from pathlib import Path

from assistant.config import AssistantConfig, ServoConfig
from assistant.servos import (MockServoHAL, duty_cycle_for_angle,
                              offset_to_physical, pulse_us_for_angle)


class TestServoMath(unittest.TestCase):
    def test_centre_offset_is_90_degrees(self):
        self.assertEqual(offset_to_physical(0.0), 90.0)

    def test_pulse_range(self):
        cfg = ServoConfig()
        self.assertEqual(pulse_us_for_angle(0, cfg), 500)
        self.assertEqual(pulse_us_for_angle(180, cfg), 2500)
        self.assertEqual(pulse_us_for_angle(90, cfg), 1500)

    def test_duty_cycle_at_centre(self):
        # 1500us pulse in a 20ms (50Hz) period = 7.5%
        self.assertAlmostEqual(duty_cycle_for_angle(90, ServoConfig()), 0.075)

    def test_mock_hal_logs(self):
        hal = MockServoHAL()
        hal.set_pan_tilt(10, -5)
        hal.centre()
        self.assertEqual(hal.log, [(10, -5), (0.0, 0.0)])


class TestConfig(unittest.TestCase):
    def test_round_trip_json(self):
        cfg = AssistantConfig()
        cfg.tracking.kp_pan = 42.0
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            cfg.save(p)
            loaded = AssistantConfig.load(p)
        self.assertEqual(loaded.tracking.kp_pan, 42.0)
        self.assertEqual(loaded.vision.cosine_threshold, 0.363)


if __name__ == "__main__":
    unittest.main()
