"""M4 step B: recognition evaluation on LFW + own (P01) data.

Run from the repo root:  python scripts\\eval\\run_lfw_eval.py
No database, key or encryption is used. Outputs go to data/private/eval/ (git-ignored).
Strategy and threshold are chosen on val only. This measures recognition, not liveness.
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".3gp", ".m4v"}
ATTACKS = {"phone_screen", "video_replay", "print"}
OWN = "P01"


def frame_indices(total, n):
    """n evenly spaced frame numbers (all frames if the clip is shorter)."""
    if total <= n:
        return list(range(total))
    return [int((i + 0.5) * total / n) for i in range(n)]


def vote(ids):
    """Identity matched in more than half of the usable frames, else None."""
    if not ids:
        return None
    who, count = Counter(ids).most_common(1)[0]
    return who if who is not None and count > len(ids) / 2 else None


def pick_threshold(impostor, genuine_scores, far_cap):
    """Lowest threshold whose weighted val FAR is within the cap (lowest FRR)."""
    values = [s for s, _ in impostor] + list(genuine_scores)
    candidates = sorted(set(values + [float(np.nextafter(v, np.inf)) for v in values]))
    total = sum(w for _, w in impostor)
    for t in candidates:
        if sum(w for s, w in impostor if s >= t) / total <= far_cap + 1e-12:
            return t
    raise ValueError("no threshold satisfies the FAR cap")


def attack_of(row):
    """Attack label for a manifest row, or None for a bona fide row."""
    for col in ("attack_type", "capture_type"):
        if row[col] in ATTACKS:
            return row[col]
    return "unlabelled_attack" if row["session_id"].startswith(("A1_", "A2_")) else None


def load_frames(path, n):
    import cv2
    from app.vision.engine import read_image

    if path.suffix.lower() not in VIDEO_EXT:
        return [(0, read_image(path))]
    # Count by decoding: the frame count in phone video headers is unreliable.
    cap = cv2.VideoCapture(str(path))
    total = 0
    while cap.grab():
        total += 1
    cap.release()
    wanted = set(frame_indices(total, n))
    cap = cv2.VideoCapture(str(path))
    frames = []
    for i in range(total):
        if not cap.grab():
            break
        if i in wanted:
            ok, img = cap.retrieve()
            if ok:
                frames.append((i, img))
    cap.release()
    if not frames:
        raise RuntimeError(f"could not read any frame from {path}")
    return frames


def pct(num, den):
    return f"{100 * num / den:.1f}% ({num:g}/{den:g})" if den else "n/a (0 samples)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data" / "private")
    ap.add_argument("--models", type=Path, default=ROOT / "models")
    ap.add_argument("--frames", type=int, default=10)
    ap.add_argument("--far-cap", type=float, default=0.01)
    args = ap.parse_args()

    sys.path.insert(0, str(ROOT / "backend"))
    from app.vision.engine import FaceEngine
    from app.vision.matching import decide, student_scores

    engine = FaceEngine(args.models / "face_detection_yunet_2023mar.onnx",
                        args.models / "face_recognition_sface_2021dec.onnx")
    with open(args.data / "manifest.csv", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    for k, row in enumerate(rows, 1):
        path = args.data / row["relative_path"]
        row["is_clip"] = path.suffix.lower() in VIDEO_EXT
        row["attack"] = attack_of(row)
        row["frames"] = [(i, engine.analyse(img)) for i, img in load_frames(path, args.frames)]
        row["ok"] = [r.central.embedding for _, r in row["frames"] if r.status == "ok"]
        if k % 50 == 0 or k == len(rows):
            print(f"processed {k}/{len(rows)}", flush=True)

    templates = defaultdict(list)
    for row in rows:
        if row["split"] == "enroll" and not row["attack"]:
            templates[row["participant_id"]].extend(row["ok"])
    enrolled = {r["participant_id"] for r in rows if r["split"] == "enroll"}
    gallery = {p: np.vstack(v) for p, v in templates.items() if v}

    val = [r for r in rows if r["split"] == "val" and not r["attack"] and r["ok"]]
    test = [r for r in rows if r["split"] == "test"]

    # Choose strategy and threshold on val only. Each sample has total weight 1,
    # so a 10-frame clip does not count ten times as much as a still.
    results = {}
    for strategy in ("max", "mean"):
        impostor, genuine = [], []
        for r in val:
            for emb in r["ok"]:
                scores = student_scores(emb, gallery, strategy)
                best = max(scores, key=scores.get)
                w = 1 / len(r["ok"])
                if r["participant_id"] in enrolled:
                    genuine.append((float(scores[best]), w, best == r["participant_id"]))
                else:
                    impostor.append((float(scores[best]), w))
        if not impostor or not genuine:
            sys.exit("val needs both enrolled and unknown identities to set a threshold")
        t = pick_threshold(impostor, [g[0] for g in genuine], args.far_cap)
        total = sum(w for _, w, _ in genuine)
        correct = sum(w for s, w, right in genuine if right and s >= t) / total
        frr = sum(w for s, w, _ in genuine if s < t) / total
        far = sum(w for s, w in impostor if s >= t) / sum(w for _, w in impostor)
        results[strategy] = (correct, t, frr, far)
    strategy = max(results, key=lambda s: results[s][0])  # tie keeps "max"
    threshold = results[strategy][1]

    per_frame = []
    for r in rows:
        decisions = []
        for index, res in r["frames"]:
            out = {"sample_id": r["sample_id"], "participant_id": r["participant_id"],
                   "split": r["split"], "session_id": r["session_id"],
                   "attack": r["attack"] or "", "frame": index, "status": res.status,
                   "reasons": "", "blur": "", "score": "", "decision": "", "matched_id": ""}
            if res.central is not None:
                out["reasons"] = ";".join(res.central.reasons)
                out["blur"] = res.central.blur if res.central.blur is not None else ""
            if res.status == "ok" and r["split"] != "enroll":
                d = decide(student_scores(res.central.embedding, gallery, strategy), threshold)
                who = d.student_id if d.status == "matched" else None
                decisions.append(who)
                out.update(score=f"{d.score:.4f}", decision=d.status, matched_id=who or "")
            per_frame.append(out)
        r["decisions"] = decisions
        r["final"] = vote(decisions)

    lines = ["RECOGNITION EVALUATION (cosine scores, not probabilities)",
             f"model: {engine.model_version}",
             f"frames per clip: {args.frames}; clip decision = majority of usable frames",
             f"gallery: {len(gallery)} of {len(enrolled)} enrolled identities have templates",
             "", f"VAL (threshold rule: lowest FRR with FAR <= {args.far_cap:.1%})"]
    for s, (correct, t, frr, far) in results.items():
        lines.append(f"  {s:4s} threshold={t:.4f} correct={correct:.1%} FRR={frr:.1%} FAR={far:.1%}")
    lines += [f"  chosen: strategy={strategy}, threshold={threshold:.6f}", "",
              "UNUSABLE FRAMES (no_face / rejected, out of all frames)"]
    for key in sorted({(r["split"], r["session_id"] if r["participant_id"] == OWN else "LFW")
                       for r in rows}):
        group = [res.status for r in rows for _, res in r["frames"]
                 if (r["split"], r["session_id"] if r["participant_id"] == OWN else "LFW") == key]
        lines.append(f"  {key[0]:6s} {key[1]:12s} no_face={group.count('no_face')} "
                     f"rejected={group.count('rejected')} of {len(group)}")

    def known_block(title, group):
        usable = [r for r in group if r["ok"]]
        right = sum(r["final"] == r["participant_id"] for r in usable)
        rejected = sum(r["final"] is None for r in usable)
        frames = [(d, r["participant_id"]) for r in usable for d in r["decisions"]]
        lines.extend([title,
                      f"  samples={len(group)} usable={len(usable)}",
                      f"  accuracy={pct(right, len(usable))}  FRR={pct(rejected, len(usable))}  "
                      f"wrong identity={pct(len(usable) - right - rejected, len(usable))}",
                      f"  correct out of ALL samples={pct(right, len(group))}",
                      f"  per frame: accuracy={pct(sum(d == p for d, p in frames), len(frames))}"])

    bona = [r for r in test if not r["attack"]]
    lines += ["", "TEST"]
    known_block("LFW known identities",
                [r for r in bona if r["participant_id"] in enrolled and r["participant_id"] != OWN])
    unknown = [r for r in bona if r["participant_id"] not in enrolled]
    usable = [r for r in unknown if r["ok"]]
    lines += ["LFW unknown identities",
              f"  samples={len(unknown)} usable={len(usable)}",
              f"  FAR={pct(sum(r['final'] is not None for r in usable), len(usable))}"]
    own = [r for r in bona if r["participant_id"] == OWN]
    for session, clip in sorted({(r["session_id"], r["is_clip"]) for r in own}):
        known_block(f"{OWN} {session} {'clips' if clip else 'stills'}",
                    [r for r in own if (r["session_id"], r["is_clip"]) == (session, clip)])

    lines += ["", f"ATTACKS (accepted as {OWN} means the attack succeeded)"]
    attacks = [r for r in rows if r["attack"] and r["split"] != "enroll"]
    for split, kind in sorted({(r["split"], r["attack"]) for r in attacks}):
        group = [r for r in attacks if (r["split"], r["attack"]) == (split, kind)]
        lines += [f"{split} {kind}: n={len(group)}, with a usable face={sum(bool(r['ok']) for r in group)}",
                  f"  accepted (still or clip majority)={pct(sum(r['final'] == OWN for r in group), len(group))}",
                  f"  accepted in ANY sampled frame={pct(sum(OWN in r['decisions'] for r in group), len(group))}"]

    n_attack = sum(r["split"] == "test" for r in attacks)
    lines += ["", "LIMITATIONS",
              "- LFW is public web photos, not a consented class.",
              f"- Test spoof samples: {n_attack} (target 100+). No print attacks.",
              f"- Val attack samples: {sum(r['split'] == 'val' for r in attacks)}; "
              "no spoof threshold was tuned.",
              "- No liveness / anti-spoof check is applied here: recognition only.",
              "- Frames from one clip are correlated, so per-frame counts are not independent."]

    out_dir = args.data / "eval"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "per_sample.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(per_frame[0]))
        writer.writeheader()
        writer.writerows(per_frame)
    (out_dir / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwritten to {out_dir}")


if __name__ == "__main__":
    main()