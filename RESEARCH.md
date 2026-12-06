# Research notes — stack confirmation (checked 2026-12-06)

Brief verification pass before coding. Conclusions that affect the design:

## Vision — YuNet + SFace (OpenCV Zoo)
- Files: `face_detection_yunet_2023mar.onnx` (~230-340 KB) and
  `face_recognition_sface_2021dec.onnx` (~37 MB). **Use the 2023mar YuNet
  with OpenCV 4.x** — the newer `2026may` YuNet targets OpenCV 5.x only.
  (An early draft of our plan said "SFace 2023dec"; the actual current
  Zoo file is **2021dec** — corrected here and in config.)
- Built into OpenCV ≥ 4.5.4 as `cv2.FaceDetectorYN` / `cv2.FaceRecognizerSF`
  (package: `opencv-contrib-python`). YuNet returns bbox + 5 landmarks;
  call `setInputSize` to the frame size before every `detect`.
- Detector starting values from the official sample: score threshold
  **0.9**, NMS **0.3**, top_k **5000**.
- SFace embeddings are **128-dimensional**. Same-person thresholds from
  the official sample: **cosine ≥ 0.363** or normalised L2 ≤ 1.128.
  These are starting points — Chapter 4 should include a small threshold
  calibration with the group's own genuine/impostor pairs.
- Download with redirects followed (`curl -L`) — the Zoo files are
  Git-LFS tracked; without `-L` you get a pointer file, not the model.

## Speech
- **Vosk**: `vosk-model-small-en-us-0.15` (~40 MB) remains the right
  small model — streaming, fully offline, expects **16 kHz mono**
  audio, and fits comfortably in the Pi 4's 4 GB alongside the vision
  models. The Pi 4 has no mic input: a USB microphone is required
  (already implied by the budget's USB mic/speaker).
- **eSpeak NG** stays the TTS choice (tiny, robotic, zero setup);
  Piper is the documented upgrade path if voice quality is criticised —
  same SpeechOut interface, so it is a drop-in later change.

## Servos — PCA9685 + MG996R
- PCA9685: 16-channel, 12-bit PWM over I2C (default address 0x40).
  On the Pi use `adafruit-circuitpython-pca9685`; standard servo drive
  is **50 Hz**, pulse **500-2500 µs** maps 0-180° (centre 1500 µs =
  7.5% duty). Our `servos.py` computes duty from first principles so the
  mock and real backends share the same maths.
- Servos powered from a **separate 5-6V supply, common ground** — never
  the Pi rail (brown-out resets). Unchanged from the amendment pack.
- Software limits from the amendment: pan ±75°, tilt ±30°.

## Display — 1.3" OLED
- The common 1.3" 128x64 I2C OLED is **SH1106**, not SSD1306 (different
  driver, 2px column offset). On the Pi use `luma.oled`'s `sh1106`
  device at 0x3C. Our renderer produces a 128x64 boolean grid, so the
  same drawing code feeds the mock and the real panel.

## What did NOT change
Architecture, module list and the consent-based enrolment rule are all
as proposed. The only corrections: SFace filename (2021dec) and pinning
YuNet to the OpenCV-4.x-compatible 2023mar file.

## Addendum 2026-12-06 — target board is a Pi 4 (4 GB), not a Pi 5
Ahmad confirmed the group is using a **Raspberry Pi 4, 4 GB RAM**.
Implications, all absorbed without redesign:
- The whole stack still fits: YuNet is tiny, SFace runs per-identification
  (not per frame), Vosk small is ~40 MB. 4 GB is enough with headroom.
- The Pi 4's Cortex-A72 is slower than the Pi 5, so the code now treats
  SFace as the expensive step: detection + tracking run every frame,
  identification runs on arrival and then at most every 90 frames of
  continuous presence (`Assistant.RECHECK_FRAMES`).
- Camera Module 3 works on the Pi 4 via libcamera/Picamera2 (standard
  15-pin CSI cable — the Pi 5's 22-pin mini-CSI cable/adapter in the old
  budget is not needed).
- Power: Pi 4 official supply is 5V/3A USB-C (the Pi 5's 27W supply and
  active cooler are not needed). Servo PSU stays separate, as before.
- Budget note: the proposal budget was costed on Pi 5 prices; the Pi 4
  fallback was costed 2026-11-26 at ≈₦395k total (≈₦79k/person). The
  deck/budget documents still say Pi 5 — Ahmad/group to update them and
  confirm the supervisor is fine with the board change, since the
  original proposal spec said Pi 5.
