"""Texture PAD, step 1: MEASURE the features, decide nothing (docs/design/06 s6, 07 s7).

Run from the repo root:  python scripts/eval/run_texture_eval.py
Reads data/private/manifest.csv and data/private/liveness/{live,photo,replay}/.
Bona fide = your own samples only (P01). LFW is left out on purpose: those are web photos, so a
texture difference to your webcam would measure the camera, not liveness.
Writes data/private/eval/texture_features.csv (numbers only, no images) and prints a summary.
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))   # run_lfw_eval: same frame sampling and manifest rules
from run_lfw_eval import OWN, VIDEO_EXT, attack_of, load_frames  # noqa: E402

FEATURES = ("sharpness", "hf_ratio", "peak")
LIVENESS = {"live": "live_clip", "photo": "photo_clip", "replay": "replay_clip"}


def sample_features(frames, engine, texture_features):
    """Median of each feature over the frames that have a face; None if no frame is usable."""
    per_frame = []
    for _, img in frames:
        res = engine.analyse(img)
        if res.central is None:
            continue
        try:
            per_frame.append(texture_features(img, res.central.box))
        except ValueError:
            continue
    if not per_frame:
        return None, 0
    return {k: float(np.median([f[k] for f in per_frame])) for k in FEATURES}, len(per_frame)


def summarise(records):
    """Per group and feature: n, min, median, max. Plus how many attack samples fall inside the
    bona fide 5-95 percent range of that feature (high = that feature does not separate them)."""
    groups = {}
    for r in records:
        groups.setdefault(r["group"], []).append(r)
    lines = []
    for name in sorted(groups):
        rows = groups[name]
        lines.append(f"{name}: n={len(rows)}")
        for k in FEATURES:
            v = [r[k] for r in rows]
            lines.append(f"  {k:9s} min={min(v):10.3f} median={np.median(v):10.3f} max={max(v):10.3f}")
    bona = [r for r in records if r["group"] == "bona_fide"]
    if bona:
        lines += ["", "ATTACK SAMPLES INSIDE THE BONA FIDE 5-95% RANGE (descriptive, no threshold chosen)"]
        for name in sorted(g for g in groups if g != "bona_fide" and g != "live_clip"):
            row = [f"  {name:14s} n={len(groups[name])}"]
            for k in FEATURES:
                lo, hi = np.percentile([r[k] for r in bona], [5, 95])
                inside = sum(lo <= r[k] <= hi for r in groups[name])
                row.append(f"{k}={inside}/{len(groups[name])}")
            lines.append("  ".join(row))
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data" / "private")
    ap.add_argument("--models", type=Path, default=ROOT / "models")
    ap.add_argument("--frames", type=int, default=10)
    args = ap.parse_args()

    sys.path.insert(0, str(ROOT / "backend"))
    from app.vision.engine import FaceEngine
    from app.vision.texture_pad import texture_features

    engine = FaceEngine(args.models / "face_detection_yunet_2023mar.onnx",
                        args.models / "face_recognition_sface_2021dec.onnx")
    jobs = []   # (group, sample name, split, path)
    with open(args.data / "manifest.csv", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            kind = attack_of(row)
            if kind or row["participant_id"] == OWN:
                jobs.append((kind or "bona_fide", row["sample_id"], row["split"], args.data / row["relative_path"]))
    for folder, group in LIVENESS.items():
        for path in sorted((args.data / "liveness" / folder).glob("*")):
            if path.suffix.lower() in VIDEO_EXT:
                jobs.append((group, f"{folder}/{path.name}", "", path))

    records, skipped = [], []
    for k, (group, name, split, path) in enumerate(jobs, 1):
        feats, n_ok = sample_features(load_frames(path, args.frames), engine, texture_features)
        if feats is None:
            skipped.append((group, name))
        else:
            records.append({"group": group, "sample": name, "split": split, "frames_used": n_ok, **feats})
        if k % 25 == 0 or k == len(jobs):
            print(f"processed {k}/{len(jobs)}", flush=True)

    lines = ["TEXTURE FEATURES (median over usable frames per sample; no threshold applied)", ""]
    lines += summarise(records)
    lines += ["", f"SAMPLES WITHOUT A USABLE FACE: {len(skipped)}"]
    lines += [f"  {g}: {sum(1 for x, _ in skipped if x == g)}" for g in sorted({g for g, _ in skipped})]
    out_dir = args.data / "eval"
    out_dir.mkdir(parents=True, exist_ok=True)
    if records:
        with open(out_dir / "texture_features.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    (out_dir / "texture_summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwritten to {out_dir}")


if __name__ == "__main__":
    main()
