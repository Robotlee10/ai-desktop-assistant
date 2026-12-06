# AI-Powered Interactive Desktop Assistant

Final-year project (group of five, FUOYE Mechatronics): a Raspberry Pi 4
(4 GB RAM) desktop assistant with face recognition, offline voice interaction,
animated OLED expressions, and a **servo-actuated pan–tilt head** that
physically turns to face and follow the user.

**Status: all software is built and tested in simulation.** No hardware
is required to run this repo — every hardware-facing module has a mock
backend. See `BUILD_LOG.md` for what is proven and what awaits the Pi.

## Run it (any laptop/VM)

```bash
python3 -m unittest discover -s tests   # 45 tests
python3 main.py                          # full simulated encounter
```

## Switch the assistant ON

`run_assistant.py` is the real entry point — it runs itself. It wakes
when a face appears, tracks it, greets enrolled people by name, answers
questions **offline** and speaks the answers, then returns to standby
when you leave.

```bash
python3 run_assistant.py --source mock                     # simulation, anywhere
python3 run_assistant.py --source webcam --input keyboard  # PC: real faces, typed questions
```

The offline **Brain** (`assistant/brain.py`) answers: time, date, day,
"who am I" (from your recognised face), its name, what it can do,
simple maths ("what is 12 times 7"), jokes, greetings — and honestly
says when it doesn't know. No internet is used anywhere; an optional
online lookup can slot behind the same interface later, as the
proposal's scope allows.

## Test it for real on a PC (webcam)

The YuNet/SFace vision is plain OpenCV, so it runs on a laptop webcam
before any Pi hardware exists (servos stay mocked — the terminal shows
the angles the head would move to):

```bash
pip install opencv-contrib-python numpy
# download the two models into models/ -- see models/README.md
python3 pc_webcam_test.py --enrol-name Ahmad
# in the preview: 'e' enrols the visible face (consent prompt first),
# 'q' quits. Headless: --no-window --frames 30
```

Verified 2026-12-06: with OpenCV installed, the real YuNet + SFace
models load through this script and detection runs (a blank frame
returns no faces, as it should); with no camera attached the script
exits with a clear message instead of a traceback.

No third-party packages are needed for the simulation/tests (pure
Python 3 standard library). Real Pi backends need the packages in
`requirements-pi.txt`.

## Layout

| Module | What it does |
|---|---|
| `assistant/config.py` | All tunable numbers (thresholds, limits, model paths) |
| `assistant/tracking.py` | **Pan–tilt controller**: pixel error → P-control → smoothed, limited servo angles; nod/shake/scan gesture keyframes |
| `assistant/servos.py` | Servo HAL: mock (logs angles) + PCA9685 (real, separate servo PSU) |
| `assistant/state_machine.py` | standby → awake → listening → thinking → speaking, wake on presence, presence timeout |
| `assistant/vision.py` | Face backend interface: mock + OpenCV YuNet/SFace |
| `assistant/enrolment.py` | Consent-based enrolment store (embeddings only, local JSON, deletable) |
| `assistant/expressions.py` | The six OLED faces as code (128×64 rasteriser) |
| `assistant/display.py` | Mock display + SH1106 OLED backend |
| `assistant/speech.py` | Speech interfaces: stubs + Vosk (in) / eSpeak NG (out) |
| `assistant/app.py` | Wiring: the assistant loop + simulated/Pi builders |

## Privacy by design
- Recognition is **consent-based**: enrolment requires an explicit
  consent flag in code; unknown faces are detected but never identified.
- Only embeddings (numbers) are stored — never face images. Local file,
  no cloud. Anyone can be deleted from the store.

## On the Pi (later)
1. Download the two ONNX models + Vosk model into `models/` (RESEARCH.md).
2. `pip install -r requirements-pi.txt`
3. Swap the mock backends in `app.py` for `OpenCVVision`,
   `PCA9685ServoHAL`, `SH1106Display`, `VoskSpeechIn`, `EspeakSpeechOut`.
