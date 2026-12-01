"""Inference check: YuNet + SFace on a few local photos.
Prints real detector scores, embedding dim, cosine pairs, timings.
Not a benchmark: single runs only, no accuracy claims."""
import itertools
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
YUNET = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
SFACE = ROOT / "models" / "face_recognition_sface_2021dec.onnx"

MAX_SIDE = 640                                  # resize so longest side <= 640
FLOOR_TH = 0.3                                  # low floor, only to SEE scores
SCORE_TH = float(os.environ.get("SCORE_TH", "0.9"))  # default detector threshold


def load_image(path):
    # imdecode handles spaces/non-ASCII paths on Windows
    data = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"cannot read image: {path}")
    return img


def resize_max(img, max_side):
    h, w = img.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)),
                         interpolation=cv2.INTER_AREA)
    return img


def main(paths):
    if len(paths) < 1:
        print("usage: inference_check.py img1 [img2 ...]")
        return 1
    for m in (YUNET, SFACE):
        if not m.exists():
            print(f"missing model: {m}")
            return 1

    print(f"OpenCV {cv2.__version__} | SCORE_TH={SCORE_TH} | floor={FLOOR_TH} | MAX_SIDE={MAX_SIDE}")
    detector = cv2.FaceDetectorYN.create(str(YUNET), "", (320, 320), FLOOR_TH, 0.3, 5000)
    recognizer = cv2.FaceRecognizerSF.create(str(SFACE), "")

    # sanity: blank image must give 0 faces
    blank = np.zeros((480, 640, 3), dtype=np.uint8)
    detector.setInputSize((640, 480))
    _, f = detector.detect(blank)
    print(f"blank image faces: {0 if f is None else len(f)} (expected 0)")

    embeddings = {}
    for p in paths:
        name = Path(p).name
        img = resize_max(load_image(p), MAX_SIDE)
        h, w = img.shape[:2]
        detector.setInputSize((w, h))
        t0 = time.perf_counter()
        _, faces = detector.detect(img)
        t_det = (time.perf_counter() - t0) * 1000

        if faces is None:
            print(f"{name}: {w}x{h} | no detection even at floor {FLOOR_TH} | detect {t_det:.0f} ms")
            continue

        scores = faces[:, -1]
        n_pass = int((scores >= SCORE_TH).sum())
        print(f"{name}: {w}x{h} | detections={len(faces)} | scores={np.round(scores, 3).tolist()} "
              f"| faces at {SCORE_TH}={n_pass} | detect {t_det:.0f} ms")

        best = faces[int(np.argmax(scores))]
        t0 = time.perf_counter()
        aligned = recognizer.alignCrop(img, best)
        feat = recognizer.feature(aligned)
        t_emb = (time.perf_counter() - t0) * 1000
        vec = feat.flatten().astype(np.float64)
        vec /= np.linalg.norm(vec)
        embeddings[name] = (vec, float(scores.max()))
        print(f"   embedding dim={vec.shape[0]} | best score={scores.max():.3f} | align+embed {t_emb:.0f} ms")

    print("--- cosine similarity pairs (single pairs, not a threshold or accuracy claim) ---")
    for a, b in itertools.combinations(embeddings, 2):
        sim = float(np.dot(embeddings[a][0], embeddings[b][0]))
        print(f"{a} vs {b}: {sim:.3f} (det scores {embeddings[a][1]:.3f}, {embeddings[b][1]:.3f})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))