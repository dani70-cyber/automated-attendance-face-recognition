"""Run from the repo root. Reads data/private/liveness/{live,photo,replay}/.

live clips are named left_*.mp4 / right_*.mp4 (the direction you were asked to turn).
photo and replay clips are attacks and are tried against BOTH directions.
"""
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.vision.liveness import DIRECTIONS, LandmarkDetector, judge  # noqa: E402

detector = LandmarkDetector(ROOT / "models" / "face_detection_yunet_2023mar.onnx")


def offsets_of(path, step=3):
    cap, out, i = cv2.VideoCapture(str(path)), [], 0
    while True:
        ok, img = cap.read()
        if not ok:
            break
        if i % step == 0:
            out.append(detector.offset(img))
        i += 1
    cap.release()
    if not out:
        sys.exit(f"could not read {path.name}")
    return out


for kind in ("live", "photo", "replay"):
    files = sorted(p for p in (ROOT / "data" / "private" / "liveness" / kind).glob("*")
                   if p.suffix.lower() in {".mp4", ".mov"})
    passed = trials = 0
    print(f"\n{kind.upper()}")
    for path in files:
        offsets = offsets_of(path)
        seen = [v for v in offsets if v is not None]
        span = f"{min(seen):+.2f}..{max(seen):+.2f}" if seen else "no face"
        asked = [path.name.split("_")[0].lower()] if kind == "live" else DIRECTIONS
        for direction in asked:
            ok, reason = judge(offsets, direction)
            passed += ok
            trials += 1
            print(f"  {path.name:20s} asked={direction:5s} offset={span:14s} {'PASS' if ok else 'fail'} ({reason})")
    print(f"  passed {passed}/{trials}")
