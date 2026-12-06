import datetime
import unittest

from assistant.app import build_simulated
from assistant.brain import Brain, safe_eval_arithmetic
from assistant.runtime import MockFrameSource, Runtime
from assistant.state_machine import State
from assistant.vision import MockVision

FIXED = datetime.datetime(2026, 12, 6, 9, 30)  # a Sunday


def brain():
    return Brain(now=lambda: FIXED)


class TestBrain(unittest.TestCase):
    def test_time(self):
        reply, gesture = brain().respond("what is the time")
        self.assertIn("09:30 AM", reply)
        self.assertEqual(gesture, "nod")

    def test_date_and_day(self):
        self.assertIn("Sunday", brain().respond("what is the date today")[0])
        self.assertIn("Sunday", brain().respond("what day is it")[0])

    def test_who_am_i_known_and_unknown(self):
        self.assertIn("Ahmad", brain().respond("who am i", "Ahmad")[0])
        reply, gesture = brain().respond("who am i")
        self.assertIn("not enrolled", reply)
        self.assertEqual(gesture, "shake")

    def test_capabilities_and_name(self):
        self.assertIn("offline", brain().respond("what can you do")[0])
        self.assertIn("desktop assistant", brain().respond("what is your name")[0])

    def test_maths_words_and_symbols(self):
        self.assertIn("84", brain().respond("what is 12 times 7")[0])
        self.assertIn("75", brain().respond("45 plus 30")[0])
        self.assertIn("25", brain().respond("what is 100 / 4")[0])

    def test_safe_eval_rejects_code(self):
        self.assertIsNone(safe_eval_arithmetic("__import__('os').system('x')"))
        self.assertIsNone(safe_eval_arithmetic("open('f')"))

    def test_unknown_question_is_honest(self):
        reply, gesture = brain().respond("what is the capital of France")
        self.assertIn("do not know", reply)
        self.assertEqual(gesture, "shake")

    def test_empty_input(self):
        reply, gesture = brain().respond("")
        self.assertEqual(gesture, "shake")


class TestRuntime(unittest.TestCase):
    def test_autonomous_visit(self):
        bot = build_simulated()
        vision: MockVision = bot.vision  # type: ignore[assignment]
        vision.set_faces([((320, 240), "Ahmad")])
        det = vision.detect(None)[0]
        bot.store.enrol("Ahmad", vision.embed(None, det), consent=True)

        script = ([[] for _ in range(2)]
                  + [[((500, 240), "Ahmad")] for _ in range(4)]
                  + [[((500, 240), "Ahmad")]])
        runtime = Runtime(bot, MockFrameSource(script, vision), brain=brain())
        bot.speech_in.push("what is the time")
        runtime.run(ticks=len(script), tick_seconds=0)

        self.assertIn("greeted:Ahmad", bot.log)
        self.assertEqual(runtime.current_user, "Ahmad")
        self.assertTrue(any("09:30 AM" in s for s in bot.speech_out.said),
                        bot.speech_out.said)
        self.assertTrue(any(e.startswith("heard:") for e in runtime.events))

    def test_source_running_dry_does_not_stop_runtime(self):
        bot = build_simulated()
        vision: MockVision = bot.vision  # type: ignore[assignment]
        source = MockFrameSource([], vision)
        self.assertEqual(source.read(), "idle")
        runtime = Runtime(bot, source, brain=brain())
        runtime.run(ticks=3, tick_seconds=0)  # bounded only by the caller
        self.assertIs(bot.sm.state, State.STANDBY)

    def test_standby_when_nobody_there(self):
        bot = build_simulated()
        vision: MockVision = bot.vision  # type: ignore[assignment]
        runtime = Runtime(bot, MockFrameSource([[], []], vision), brain=brain())
        runtime.run(ticks=2, tick_seconds=0)
        self.assertIs(bot.sm.state, State.STANDBY)


if __name__ == "__main__":
    unittest.main()
