"""Manifest check for the consented dataset (docs/design/07, section 4).
Validates columns, allowed values, file hashes and session separation,
then prints ACTUAL counts next to the brief's targets. Counts only, no claims.
Usage: python scripts/dataset/manifest_check.py data/private/manifest.csv [--root data/private]"""
import argparse
import csv
import hashlib
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

COLUMNS = ["sample_id", "participant_id", "split", "session_id", "capture_type",
           "attack_type", "lighting", "pose", "occlusion", "consent_ref",
           "relative_path", "sha256"]
OPTIONAL = ["derived_from"]            # proposed extra column: edited copies (log as deviation)

# Controlled vocabularies are a PROPOSAL, edit here if the pack says otherwise.
SPLITS = {"enroll", "val", "test"}
CAPTURE = {"bona_fide", "attack"}
ATTACKS = {"print", "phone_screen", "video_replay"}
LIGHTING = {"bright", "normal", "dim"}
POSES = {"frontal", "left", "right", "up", "down"}
OCCLUSION = {"none", "glasses", "mask", "other"}
PID_RE = re.compile(r"^P\d{2,3}$")

# Targets from the brief (07, section 2). Targets are not results.
TARGETS = {"identities": "30-50", "enroll per identity": "10+",
           "test sessions per enrolled identity": "3+",
           "unknown identities": "10+", "spoof samples total": "100+"}


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--root", default="data/private")
    a = ap.parse_args()
    root = Path(a.root)
    errors = []
    with open(a.manifest, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        cols = rd.fieldnames or []
        if cols[:len(COLUMNS)] != COLUMNS or any(c not in OPTIONAL for c in cols[len(COLUMNS):]):
            print(f"header mismatch.\n expected: {COLUMNS} (+ optional {OPTIONAL})\n got: {cols}")
            return 1
        rows = list(rd)

    by_id, seen_path = {}, set()
    for n, r in enumerate(rows, start=2):                  # line 1 is the header
        def bad(msg): errors.append(f"line {n} ({r.get('sample_id')}): {msg}")
        sid = r["sample_id"]
        if not sid or sid in by_id: bad("empty or duplicate sample_id")
        by_id[sid] = r
        if not PID_RE.match(r["participant_id"]): bad("participant_id must look like P01")
        if r["split"] not in SPLITS: bad(f"split not in {sorted(SPLITS)}")
        if not r["session_id"]: bad("session_id missing")
        if r["capture_type"] not in CAPTURE: bad(f"capture_type not in {sorted(CAPTURE)}")
        if r["capture_type"] == "attack" and r["attack_type"] not in ATTACKS: bad("attack rows need a valid attack_type")
        if r["capture_type"] == "bona_fide" and r["attack_type"] not in ("", "none"): bad("bona_fide rows must have no attack_type")
        if r["lighting"] not in LIGHTING: bad(f"lighting not in {sorted(LIGHTING)}")
        if r["pose"] not in POSES: bad(f"pose not in {sorted(POSES)}")
        if r["occlusion"] not in OCCLUSION: bad(f"occlusion not in {sorted(OCCLUSION)}")
        if not r["consent_ref"]: bad("consent_ref missing (no recorded consent, no row)")
        if r["relative_path"] in seen_path: bad("duplicate relative_path")
        seen_path.add(r["relative_path"])
        p = root / r["relative_path"]
        if not p.is_file(): bad(f"file not found: {p}")
        elif sha256_of(p) != r["sha256"].lower(): bad("sha256 mismatch")
    for sid, r in by_id.items():                           # edited copies stay in enrollment only
        src = r.get("derived_from") or ""
        if src:
            s = by_id.get(src)
            if s is None: errors.append(f"{sid}: derived_from {src} not in manifest")
            elif (s["participant_id"], s["split"]) != (r["participant_id"], r["split"]):
                errors.append(f"{sid}: edited copy must share participant and split with its source")
            elif r["split"] != "enroll": errors.append(f"{sid}: edited copies are not allowed in val/test")

    # session separation: a session must not feed both enrollment and val/test
    sess_splits = defaultdict(set)
    for r in rows: sess_splits[(r["participant_id"], r["session_id"])].add(r["split"] == "enroll")
    for (pid, ses), kinds in sess_splits.items():
        if len(kinds) > 1: errors.append(f"{pid} session {ses} is used for enrollment AND val/test (leakage)")

    # actual counts (real captures only; edited copies excluded)
    real = [r for r in rows if not (r.get("derived_from") or "")]
    pids = {r["participant_id"] for r in real}
    enrolled = {r["participant_id"] for r in real if r["split"] == "enroll"}
    n_enr = {p: sum(1 for r in real if r["participant_id"] == p and r["split"] == "enroll"
                    and r["capture_type"] == "bona_fide") for p in enrolled}
    n_ses = {p: len({r["session_id"] for r in real if r["participant_id"] == p
                     and r["split"] != "enroll" and r["capture_type"] == "bona_fide"}) for p in enrolled}
    spoof = defaultdict(int)
    for r in real:
        if r["capture_type"] == "attack": spoof[r["attack_type"]] += 1
    fmt = lambda d: f"min {min(d.values())}, median {statistics.median(d.values())}, max {max(d.values())}" if d else "n/a"
    print(f"manifest rows: {len(rows)} (edited copies: {len(rows) - len(real)})")
    print("ACTUAL vs TARGET (targets are not results)")
    print(f" identities (any real row): {len(pids)} | target {TARGETS['identities']}")
    print(f" unknown identities (no enrollment): {len(pids - enrolled)} | target {TARGETS['unknown identities']}")
    print(f" enroll images per enrolled identity: {fmt(n_enr)} | target {TARGETS['enroll per identity']}")
    print(f" test sessions per enrolled identity: {fmt(n_ses)} | target {TARGETS['test sessions per enrolled identity']}")
    print(f" spoof samples: {sum(spoof.values())} {dict(spoof)} | target {TARGETS['spoof samples total']}")
    if errors:
        print(f"\n{len(errors)} PROBLEM(S):")
        for e in errors[:50]: print(" -", e)
        return 1
    print("\nno problems found (columns, values, hashes, session separation)")
    return 0


if __name__ == "__main__":
    sys.exit(main())