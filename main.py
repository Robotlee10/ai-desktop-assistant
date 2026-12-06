"""Simulation demo: run the whole assistant with no hardware.

    python3 main.py

A synthetic user walks in from the right, enrols (with consent), is
greeted by name, drifts left while the head tracks them, asks a
question, then leaves and the assistant goes back to standby.
"""
from assistant.app import build_simulated
from assistant.config import AssistantConfig
from assistant.vision import MockVision


def main() -> None:
    cfg = AssistantConfig(enrolment_path="data/demo-enrolment.json")
    bot = build_simulated(cfg)
    vision: MockVision = bot.vision  # type: ignore[assignment]

    # Enrol "Ahmad" with explicit consent, using the mock identity vector.
    vision.set_faces([((320, 240), "Ahmad")])
    det = vision.detect(None)[0]
    bot.store.enrol("Ahmad", vision.embed(None, det), consent=True)
    print("Enrolled:", bot.store.names())

    # User walks in off-centre (right), head should pan towards them.
    for step in range(12):
        cx = 560 - step * 25  # drifting left towards centre
        vision.set_faces([((cx, 250), "Ahmad")])
        state = bot.step()
        pan, tilt = bot.servos.pan, bot.servos.tilt
        print(f"step {step:2d} face_x={cx:3d} state={state.value:9s} "
              f"pan={pan:+6.2f} tilt={tilt:+5.2f} face={bot.display.expression}")
        if step == 5:
            bot.speech_in.push("what is your name")
            print("  reply:", bot.converse_once())

    print("\nSpoken:", bot.speech_out.said)
    print("Log:", bot.log)
    print("\nFinal OLED face (speaking face shown last may differ):")
    bot.display.show("happy")
    print(bot.display.ascii())


if __name__ == "__main__":
    main()
