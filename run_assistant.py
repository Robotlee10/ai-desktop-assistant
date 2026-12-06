"""Switch-on entry point: the assistant, running itself.

    # On a PC with a webcam -- real faces, type your questions:
    python3 run_assistant.py --source webcam --input keyboard

    # Anywhere (server included) -- full simulation, scripted visitor:
    python3 run_assistant.py --source mock

    # On the Pi later: --source picamera --input vosk --output espeak

It wakes when a face appears, tracks it with the (mock, for now) head,
greets enrolled people by name, answers questions OFFLINE through the
Brain, speaks the answers, and goes back to standby when you leave.
Ctrl-C stops it.
"""
from __future__ import annotations

import argparse
import sys

from assistant.app import Assistant, build_simulated
from assistant.config import AssistantConfig
from assistant.display import MockDisplay
from assistant.enrolment import EnrolmentStore
from assistant.runtime import MockFrameSource, Runtime, WebcamFrameSource
from assistant.servos import MockServoHAL
from assistant.speech import KeyboardSpeechIn, StubSpeechIn, StubSpeechOut
from assistant.vision import MockVision


def build_runtime(args) -> Runtime:
    cfg = AssistantConfig()
    if args.source == "webcam":
        try:
            import cv2  # noqa: F401
        except ImportError:
            print("Webcam source needs: pip install opencv-contrib-python numpy")
            print("and the two models in models/ (see models/README.md).")
            raise SystemExit(2)
        from assistant.vision import OpenCVVision
        vision = OpenCVVision(cfg.vision)
        source = WebcamFrameSource(args.camera)
        servo_hal = MockServoHAL(cfg.servo)   # PCA9685 on the Pi later
    else:
        vision = MockVision()
        script = ([[] for _ in range(3)]
                  + [[((560 - 20 * i, 240), "Ahmad")] for i in range(8)]
                  + [[((400, 240), "Ahmad")] for _ in range(30)]
                  + [[] for _ in range(5)])
        source = MockFrameSource(script, vision)
        servo_hal = MockServoHAL(cfg.servo)

    speech_in = (KeyboardSpeechIn() if args.input == "keyboard"
                 else StubSpeechIn())
    speech_out = StubSpeechOut()  # console output; eSpeak on the Pi
    store = EnrolmentStore(cfg.enrolment_path)
    if args.source == "mock" and "Ahmad" not in store.names():
        vision.set_faces([((320, 240), "Ahmad")])
        det = vision.detect(None)[0]
        store.enrol("Ahmad", vision.embed(None, det), consent=True)
        print("[demo] enrolled 'Ahmad' (mock identity) for the simulation")

    bot = Assistant(cfg, vision, servo_hal, MockDisplay(),
                    speech_in, speech_out, store)
    return Runtime(bot, source)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=["mock", "webcam"], default="mock")
    parser.add_argument("--input", choices=["keyboard", "none"], default="none")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--ticks", type=int, default=0,
                        help="stop after N ticks (0 = run until Ctrl-C; "
                             "mock source defaults to its script length)")
    args = parser.parse_args(argv)

    runtime = build_runtime(args)
    bot = runtime.bot

    orig_say = bot.speech_out.say
    def console_say(text):
        print(f"Assistant: {text}")
        orig_say(text)
    bot.speech_out.say = console_say

    print("Assistant is ON. Standby -- show a face to wake it.")
    if args.input == "keyboard":
        print("Type a question and press Enter at any time "
              "(e.g. 'what is the time', 'what is 12 times 7').")
    # Runs until Ctrl-C (a real assistant does not switch itself off
    # after a few seconds). --ticks N bounds a run for demos/tests.
    # Mock ticks are slowed down so a human can actually interact.
    ticks = args.ticks or None
    runtime.run(ticks=ticks,
                tick_seconds=0.3 if args.source == "mock" else 0.05)
    print("Assistant off.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
