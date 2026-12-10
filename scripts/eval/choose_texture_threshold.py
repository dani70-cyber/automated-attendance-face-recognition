"""Texture PAD, step 2: choose ONE threshold on val, report on test (docs/design/06 s6, 07 s7).

Run from the repo root:  python scripts/eval/choose_texture_threshold.py
Reads  data/private/eval/texture_features.csv  (numbers only, written by run_texture_eval.py).
Writes data/private/eval/texture_threshold.json and texture_report.txt (numbers only).

Rule (one-class, so the few attack samples are not tuned on):
  feature   hf_ratio. A real face keeps fine detail, a screen/photo copy loses it.
  accept    hf_ratio >= threshold            (fail closed: no usable face means reject)
  threshold the BPCER_CAP quantile of bona fide hf_ratio on the VAL split (own samples only).
Splits are by sample = by clip, never by frame. Attack samples are only COUNTED, not used to choose.
BPCER = bona fide rejected / bona fide.  APCER = attacks accepted / attacks, reported per attack type.
"""
import argparse
import csv
import json
import math
from pathlib import Path

FEATURE = "hf_ratio"
BPCER_CAP = 0.05
BONA = ("bona_fide", "live_clip")          # live_clip has no split: reported, never used to choose
ROOT = Path(__file__).resolve().parents[2]


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r[FEATURE] = float(r[FEATURE])
    return rows


def pick_threshold(bona_values, cap=BPCER_CAP):
    """Largest threshold that rejects at most `cap` of these bona fide values (accept = value >= t).
    With few samples this is the smallest value, i.e. val BPCER 0; say so in the report."""
    if not bona_values:
        raise ValueError("no bona fide samples in val: cannot choose a threshold")
    v = sorted(bona_values)
    return v[math.floor(cap * len(v))]


def accepted(rows, t):
    return sum(r[FEATURE] >= t for r in rows)


def report(rows, t):
    """Text lines: BPCER/APCER per split and per attack type, plus the margin to the closest attack."""
    bona = [r for r in rows if r["group"] in BONA]
    attacks = [r for r in rows if r["group"] not in BONA]
    lines = [f"feature={FEATURE}  accept if >= {t:.6f}  (chosen on val bona fide only)", ""]
    for split in sorted({r["split"] for r in bona}):
        sub = [r for r in bona if r["split"] == split]
        label = split or "no split (clips)"
        lines.append(f"BPCER {label:18s} rejected {len(sub) - accepted(sub, t)}/{len(sub)}")
    lines.append("")
    for kind in sorted({r["group"] for r in attacks}):
        for split in sorted({r["split"] for r in attacks if r["group"] == kind}):
            sub = [r for r in attacks if r["group"] == kind and r["split"] == split]
            label = split or "no split (clips)"
            lines.append(f"APCER {kind:14s} {label:18s} accepted {accepted(sub, t)}/{len(sub)}")
    if attacks:
        top = max(r[FEATURE] for r in attacks)
        lines += ["", f"highest attack {FEATURE} = {top:.6f}; threshold = {t:.6f}; "
                      f"{'attacks stay below the threshold' if top < t else 'an attack reaches the threshold'}"]
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data" / "private")
    args = ap.parse_args()
    rows = load(args.data / "eval" / "texture_features.csv")

    counts = {}
    for r in rows:
        counts[(r["group"], r["split"])] = counts.get((r["group"], r["split"]), 0) + 1
    lines = ["SAMPLES (group, split): count"] + [f"  {g:12s} {s or '-':8s} {n}" for (g, s), n in sorted(counts.items())]

    val = [r[FEATURE] for r in rows if r["group"] == "bona_fide" and r["split"] == "val"]
    t = pick_threshold(val)
    lines += ["", f"val bona fide n={len(val)}: with so few samples the threshold is near the lowest val value", ""]
    lines += report(rows, t)
    lines += ["", "NOT PROVEN: tiny sample, one person, bona fide and attacks may differ in camera or medium,",
              "print attacks not tested, a high-quality replay may pass (doc 06 s6)."]

    out = args.data / "eval"
    (out / "texture_threshold.json").write_text(
        json.dumps({"feature": FEATURE, "threshold": t, "rule": "accept if value >= threshold",
                    "chosen_on": "val bona fide", "bpcer_cap": BPCER_CAP}, indent=2), encoding="utf-8")
    (out / "texture_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
