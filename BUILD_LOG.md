# Build log & roadmap

## 2026-12-06 (later) — Fix: assistant switched itself off after ~5 s
Ahmad ran the mock mode on his Oracle server: greeting printed, then
"Assistant off." Cause: the mock run was bounded to the 46-tick demo
script at 10 ticks/second. A real assistant does not do that. Fixed:
runs are unbounded by default (Ctrl-C stops; `--ticks N` bounds a demo
run), mock ticks slowed to 0.3 s so a human can interact, and a frame
source running dry now idles in standby instead of ending the run.
46 tests passing; verified live — it answered a typed question, greeted
the visitor, and was still running when killed externally.

## 2026-12-06 (later) — Autonomous runtime + offline Brain
Ahmad's correction: the assistant must run itself, not be driven by a
test script — switch on, it looks for faces, recognises, interacts,
and answers questions (time etc.) fully offline, per the proposal
(offline core; online only as an optional enhancement).
- `assistant/brain.py`: offline Q&A — time/date/day (real clock),
  who-am-I (uses recognised name), name, capabilities, simple maths
  (AST-safe, no eval), jokes, greetings; honest don't-know + shake.
  Found-and-fixed bug: "times" matched the time intent — now word-boundary.
- `assistant/runtime.py`: the autonomous loop (frame → wake/track/
  greet-by-name → listen → brain → speak + nod/shake → standby on
  departure), frame sources injected (webcam / mock; Pi camera later).
- `run_assistant.py`: the switch-on entry point (`--source mock|webcam`,
  `--input keyboard|none`; Vosk mic + eSpeak slot in on the Pi).
- Suite: 45 tests, all passing. Mock run verified end-to-end: typed
  "what is the time" was answered with the real time, and the scripted
  visitor was greeted by name when his face appeared.

## 2026-12-06 (later) — PC webcam test added + real OpenCV path verified
`pc_webcam_test.py`: real YuNet/SFace against a PC webcam, project
tracking controller + enrolment store, mock servos (terminal shows the
angles). Keys: 'e' enrol (terminal consent prompt), 'q' quit;
`--no-window --frames N` for headless. 3 new tests (35 total, passing).
Verified on this VM with OpenCV 5.1 in a venv: both real models load
through the script, detection on a blank frame returns [], and with no
camera attached it exits cleanly with a clear message (code 3). Not yet
run against a real face/camera — that is Ahmad's PC test.

## 2026-12-06 (later) — Target board changed: Pi 4, 4 GB RAM
Ahmad confirmed the group is using a Pi 4 (4 GB), not a Pi 5. Docs
updated (README, RESEARCH addendum). One code change for the slower
CPU: SFace identification no longer runs every frame — it runs on a
face's arrival and at most every 90 frames of continuous presence;
YuNet detection + tracking still run per frame. Tests: 32 passing
(same suite, app test adjusted for the recheck interval).

## 2026-12-06 — Software build, simulation-first (Ahmad, solo start)

Research pass first (`RESEARCH.md`): stack confirmed; two corrections —
SFace model file is `face_recognition_sface_2021dec.onnx`, and YuNet
must be the `2023mar` file for OpenCV 4.x.

Built in order, tested at each stage — **32 unit tests, all passing**
(`python3 -m unittest discover -s tests`), plus a full simulated
encounter demo (`python3 main.py`): a synthetic user is enrolled with
consent, greeted by name, tracked by the pan servo as they drift across
the frame, holds a stub conversation, and a stranger is detected but
never identified.

| Stage | Status |
|---|---|
| (a) Config + skeleton | ✅ done, config JSON round-trip tested |
| (b) Pan–tilt tracking controller + gestures | ✅ done, 10 tests (direction, deadband, limits, rate limit, convergence, gesture bounds) |
| (c) State machine (standby/awake/listening/thinking/speaking) | ✅ done, fake-clock timeout tests |
| (d) Vision interface + enrolment store (mock backend; OpenCV backend written, needs Pi to run) | ✅ mock tested: consent gate, identify, unknown, persistence, delete |
| (e) Expression renderer — six faces | ✅ done, all distinct, speaking mouth animates |
| (f) Speech interfaces (stubs; Vosk/eSpeak backends written, need Pi) | ✅ stub + command-construction tests |

## Known tuning point for the hardware phase
The tracking controller accumulates Kp × error each step (integral-like
behaviour): smooth in simulation, but on the real head the group must
log error-vs-time and tune Kp / smoothing / max-step — that tuning *is*
the Chapter 4 tracking experiment (centring error, settling time,
overshoot) from the amendment pack.

## What awaits hardware (nothing else blocks)
- [ ] Pi 4 (4 GB) + Camera Module 3: run `OpenCVVision`, calibrate SFace threshold
- [ ] PCA9685 + 2× MG996R + separate 5-6V PSU: run `PCA9685ServoHAL`, tune tracking gains
- [ ] SH1106 OLED: run `SH1106Display`, check face legibility at 128×64
- [ ] USB mic/speaker: run `VoskSpeechIn` + `EspeakSpeechOut`
- [ ] Group: pick wake interaction (presence-only vs push-to-talk) — state machine supports both

## Not done / not claimed
- Pushed 2026-12-06 to github.com/Robotlee10/ai-desktop-assistant (public, commit 50e01e6) at Ahmad's request.
- OpenCV/Vosk/PCA9685/SH1106 backends are written but **untested on
  hardware** — they have never run against a real Pi. Only the mock
  path is proven.
