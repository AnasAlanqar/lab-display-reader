"""
Main reading loop. Run this after rois.json has been created with roi_tool.py.

  python src/main.py --config config.yaml            # headless, prints readings
  python src/main.py --config config.yaml --show      # + live annotated window (needs ssh -X)

Ctrl+C to stop.
"""

import argparse
import json
import time

import cv2
import yaml

from camera import Camera
from stabilizer import Stabilizer
from ocr_engine import PaddleOCRRecognizer
from cleaners import clean_smart


def load_config(path):
    with open(path) as f:
        return yaml.safe_load(f)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--rois", default="rois.json")
    parser.add_argument("--show", action="store_true",
                         help="open a live annotated window (requires ssh -X/-Y)")
    args = parser.parse_args()

    cfg = load_config(args.config)
    cam_cfg = cfg["camera"]
    ocr_cfg = cfg["ocr"]
    stab_cfg = cfg.get("stabilizer", {})

    with open(args.rois) as f:
        rois = json.load(f)
    if not rois:
        print("No ROIs defined yet. Run roi_tool.py first.")
        return

    cam = Camera(
        mode=cam_cfg["mode"],
        device=cam_cfg.get("device", "/dev/video0"),
        width=cam_cfg.get("width", 1280),
        height=cam_cfg.get("height", 720),
        fps=cam_cfg.get("fps", 30),
        csi_camera_index=cam_cfg.get("csi_index", 0),
    )
    stab = Stabilizer(alpha=stab_cfg.get("alpha", 0.35))
    ocr = PaddleOCRRecognizer(ocr_cfg["model_path"], ocr_cfg["dict_path"])

    first = cam.read()
    if first is None:
        print("Failed to read a frame from the camera. Check camera.mode / device in config.yaml.")
        return
    stab.set_reference(first)

    print(f"Running with {len(rois)} ROI(s). Ctrl+C to stop.")
    try:
        while True:
            frame = cam.read()
            if frame is None:
                continue

            H = stab.update(frame)
            readings = {}

            for r in rois:
                box = stab.warp_box(r["box"], H)
                x1, y1, x2, y2 = [int(v) for v in box]
                H_img, W_img = frame.shape[:2]
                # Clamp into frame AND keep x2>=x1, y2>=y1 so an off-screen box
                # yields an empty crop, never a negative-index (wrong) slice.
                x1 = min(max(0, x1), W_img)
                y1 = min(max(0, y1), H_img)
                x2 = min(max(x1, x2), W_img)
                y2 = min(max(y1, y2), H_img)
                crop = frame[y1:y2, x1:x2]

                text, conf = ocr.recognize(crop)
                value = clean_smart(text)
                readings[r["name"]] = {"raw": text, "value": value, "conf": round(conf, 3)}

                if args.show:
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    cv2.putText(frame, f"{r['name']}:{text}", (x1, max(0, y1 - 6)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

            print(readings)

            if args.show:
                cv2.imshow("reader", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        cam.release()
        if args.show:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
