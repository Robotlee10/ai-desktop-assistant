"""PC webcam test: real YuNet/SFace vision against a laptop/PC webcam.

Everything except the camera is the project's real code: OpenCVVision
(YuNet + SFace), the pan-tilt tracking controller and the consent-based
enrolment store. Servos are the mock HAL, so the terminal shows the
angles the real head *would* move to.

Setup (PC):
    pip install opencv-contrib-python numpy
    # download the two models into models/ -- see models/README.md
    python3 pc_webcam_test.py --enrol-name Ahmad

Keys in the preview window:
    e  enrol the current face under --enrol-name (asks for consent in
       the terminal first -- enrolment is consent-based by design)
    q  quit

Headless check (no window, e.g. on a server with a camera):
    python3 pc_webcam_test.py --no-window --frames 30

With no camera attached it exits with a clear message, not a traceback.
"""
from __future__ import annotations

import argparse
import sys

from assistant.config import AssistantConfig
from assistant.enrolment import EnrolmentStore
from assistant.servos import MockServoHAL
from assistant.tracking import PanTiltController


def process_frame(vision, tracker: PanTiltController, hal: MockServoHAL,
                  store: EnrolmentStore, frame, identify: bool = True) -> dict:
    """One frame through the real pipeline. Returns a summary dict --
    kept separate from the camera loop so it is unit-testable."""
    detections = vision.detect(frame)
    info = {"faces": len(detections), "pan": hal.pan, "tilt": hal.tilt,
            "identity": None}
    if not detections:
        return info
    primary = max(detections, key=lambda d: d.confidence)
    pan, tilt = tracker.update(primary.centre)
    hal.set_pan_tilt(pan, tilt)
    info.update(pan=pan, tilt=tilt)
    if identify:
        match = store.identify(vision.embed(frame, primary))
        info["identity"] = match[0] if match else "unknown"
    return info


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enrol-name", default="",
                        help="name to enrol when you press 'e'")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--no-window", action="store_true",
                        help="no preview window (headless)")
    parser.add_argument("--frames", type=int, default=0,
                        help="stop after N frames (0 = until 'q')")
    args = parser.parse_args(argv)

    try:
        import cv2
    except ImportError:
        print("OpenCV is not installed. Run: pip install opencv-contrib-python numpy")
        return 2
    from assistant.vision import OpenCVVision

    cfg = AssistantConfig()
    try:
        vision = OpenCVVision(cfg.vision)
    except Exception as exc:
        print(f"Could not load the YuNet/SFace models: {exc}")
        print("Download them into models/ first -- see models/README.md")
        return 2

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        print(f"No camera available at index {args.camera}. "
              "On a server with no camera this test cannot run -- "
              "use main.py (simulation) there instead.")
        return 3

    tracker = PanTiltController(cfg.tracking, cfg.camera.width, cfg.camera.height)
    hal = MockServoHAL(cfg.servo)
    store = EnrolmentStore(cfg.enrolment_path)
    print(f"Enrolled: {store.names() or '(nobody yet)'}")
    print("Press 'e' to enrol the visible face, 'q' to quit.")

    frame_no = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Camera stopped delivering frames.")
                break
            frame_no += 1
            info = process_frame(vision, tracker, hal, store, frame)
            if frame_no % 10 == 0 or info["faces"] == 0:
                print(f"frame {frame_no:4d} faces={info['faces']} "
                      f"pan={info['pan']:+6.2f} tilt={info['tilt']:+5.2f} "
                      f"identity={info['identity']}")
            if args.frames and frame_no >= args.frames:
                break
            if not args.no_window:
                cv2.imshow("AI Desktop Assistant - PC webcam test", frame)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if key == ord("e"):
                    _enrol_current(args, vision, store, frame)
    finally:
        cap.release()
        if not args.no_window:
            cv2.destroyAllWindows()
    print(f"Done. {frame_no} frames processed.")
    return 0


def _enrol_current(args, vision, store: EnrolmentStore, frame) -> None:
    if not args.enrol_name:
        print("Restart with --enrol-name <name> to enrol.")
        return
    detections = vision.detect(frame)
    if not detections:
        print("No face visible -- nothing to enrol.")
        return
    answer = input(f"Enrol '{args.enrol_name}'? Consent given? [y/N] ").strip().lower()
    if answer != "y":
        print("Enrolment cancelled (consent is required).")
        return
    primary = max(detections, key=lambda d: d.confidence)
    store.enrol(args.enrol_name, vision.embed(frame, primary), consent=True)
    print(f"Enrolled {args.enrol_name}. Enrolled now: {store.names()}")


if __name__ == "__main__":
    sys.exit(main())
