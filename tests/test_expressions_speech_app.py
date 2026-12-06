import unittest

from assistant import expressions
from assistant.app import build_simulated
from assistant.display import MockDisplay
from assistant.speech import EspeakSpeechOut, StubSpeechIn, StubSpeechOut
from assistant.state_machine import State
from assistant.vision import MockVision


class TestExpressions(unittest.TestCase):
    def test_all_six_render_at_right_size(self):
        for name in expressions.EXPRESSIONS:
            grid = expressions.render(name)
            self.assertEqual(len(grid), 64)
            self.assertTrue(all(len(row) == 128 for row in grid))
            self.assertTrue(any(any(row) for row in grid), name)

    def test_faces_are_distinct(self):
        grids = {name: expressions.render(name) for name in expressions.EXPRESSIONS}
        names = list(grids)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                self.assertNotEqual(grids[a], grids[b], f"{a} vs {b}")

    def test_speaking_mouth_animates(self):
        self.assertNotEqual(expressions.render("speaking", 0),
                            expressions.render("speaking", 1))

    def test_unknown_expression_raises(self):
        with self.assertRaises(ValueError):
            expressions.render("confused")

    def test_mock_display_records(self):
        d = MockDisplay()
        d.show("happy")
        self.assertEqual(d.expression, "happy")
        self.assertIn("#", d.ascii())


class TestSpeech(unittest.TestCase):
    def test_stubs(self):
        sin = StubSpeechIn(["hello"])
        self.assertEqual(sin.listen(), "hello")
        self.assertEqual(sin.listen(), "")
        sout = StubSpeechOut()
        sout.say("hi")
        self.assertEqual(sout.said, ["hi"])

    def test_espeak_command(self):
        cmd = EspeakSpeechOut().command_for("hello world")
        self.assertEqual(cmd[0], "espeak-ng")
        self.assertIn("hello world", cmd)


class TestAppSimulation(unittest.TestCase):
    def test_full_simulated_encounter(self):
        bot = build_simulated()
        vision: MockVision = bot.vision  # type: ignore[assignment]
        vision.set_faces([((320, 240), "Ahmad")])
        det = vision.detect(None)[0]
        bot.store.enrol("Ahmad", vision.embed(None, det), consent=True)

        # Stranger present first: detected, never identified/greeted.
        vision.set_faces([((320, 240), "Stranger")])
        bot.step()
        self.assertIn("unknown-face", bot.log)

        # Stranger leaves; Ahmad arrives off-centre: greeted, head pans.
        vision.set_faces([])
        bot.step()
        vision.set_faces([((560, 240), "Ahmad")])
        for _ in range(6):
            state = bot.step()
        self.assertIs(state, State.AWAKE)
        self.assertIn("greeted:Ahmad", bot.log)
        self.assertTrue(any("Ahmad" in s for s in bot.speech_out.said))
        self.assertGreater(bot.servos.pan, 0.0)
        self.assertEqual(bot.display.expression, "neutral")

        # A short exchange runs through the stub speech path.
        bot.speech_in.push("what is your name")
        reply = bot.converse_once()
        self.assertIn("desktop assistant", reply)


if __name__ == "__main__":
    unittest.main()
