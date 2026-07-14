# lab-display-reader

Standalone, single-Pi program: reads numeric digital displays via PaddleOCR
(onnx, CPU-only), stays locked onto the display through camera shake via
ORB+RANSAC tracking, and lets you draw / redraw the reading boxes live over SSH.

No web server, no MQTT, no multi-device stuff — just SSH in and run it.

## What's in here

```
src/camera.py       camera capture — USB webcam or Pi CSI camera, picked by config
src/stabilizer.py   ORB+RANSAC shake compensation
src/roi_tool.py      draw / redraw the reading boxes (OpenCV window over ssh -X)
src/ocr_engine.py    PaddleOCR recognition (onnx runtime)
src/cleaners.py      raw text -> clean numeric value
src/main.py          main loop: capture -> stabilize -> crop -> OCR -> print
config.yaml          all settings, including the camera port switch
```

## 1. Pi setup (one-time)

Raspberry Pi OS (Bookworm or later), Pi 5.

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip libatlas-base-dev libopenjp2-7 v4l-utils
```

If you'll use the **CSI ribbon camera**, also install the camera stack (usually
already present on Raspberry Pi OS):

```bash
sudo apt install -y rpicam-apps
```

If you'll use a **USB webcam**, nothing extra is needed beyond `v4l-utils`
(used to find the device path).

## 2. Get the code onto the Pi

Once this repo is on GitHub:

```bash
ssh ubuntu@anaspi
git clone https://github.com/<your-username>/lab-display-reader.git
cd lab-display-reader
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Add the OCR model files

These aren't tiny text, so they're not auto-generated — copy them onto the Pi
into `models/`:

```
models/en_PP-OCRv5_mobile_rec.onnx
models/ppocrv5_dict.txt
```

From your laptop:

```bash
scp en_PP-OCRv5_mobile_rec.onnx ppocrv5_dict.txt ubuntu@anaspi:~/lab-display-reader/models/
```

## 4. Set the camera port

Edit `config.yaml`:

```yaml
camera:
  mode: usb          # or: csi
  device: /dev/video0 # only used for usb — find yours with:  v4l2-ctl --list-devices
  csi_index: 0        # only used for csi
```

That's the only place you touch when swapping a USB camera for the CSI module
or vice versa — nothing else in the code changes.

## 5. Draw the reading boxes

This opens a live OpenCV window, so you need X11 forwarding:

```bash
ssh -X ubuntu@anaspi     # -Y instead of -X on macOS if -X is slow/broken
```

(On your laptop you need an X server running: XQuartz on macOS, VcXsrv/X410 on
Windows, usually built-in on Linux.)

```bash
cd lab-display-reader
source .venv/bin/activate
python src/roi_tool.py
```

- **left-click + drag** — draw a new box around a digit field
- **u** — undo last box
- **c** — clear all boxes
- **s** — save to `rois.json`
- **q** — quit

Re-run this any time to redraw — it loads your existing `rois.json` so you can
just fix the one box that's off, no need to redo everything.

## 6. Run it

```bash
python src/main.py                 # headless, prints readings to terminal
python src/main.py --show          # + live annotated window (needs ssh -X)
```

Output per frame looks like:

```
{'field_1': {'raw': '23.4', 'value': 23.4, 'conf': 0.981}}
```

Ctrl+C to stop.

## Notes

- If the camera gets bumped hard enough that the boxes drift off the display,
  just re-run `roi_tool.py` and redraw — no need to touch any code.
- Small bumps are absorbed automatically by the ORB+RANSAC tracker, that's
  its whole job.
- `rois.json` is gitignored on purpose — it's specific to wherever the camera
  is physically mounted for a given display, not something to version.
