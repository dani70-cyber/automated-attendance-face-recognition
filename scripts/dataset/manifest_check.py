"""Manifest check for the dataset (docs/design/07, section 4).
Validates columns, allowed values, consent_ref kinds, file hashes and session
separation, then prints ACTUAL counts (own images and public images apart)
next to the brief's targets. Counts only, no claims.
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
# "unknown" = not labelled (public web photos); own photos should use real labels.
LIGHTING = {"bright", "normal", "dim", "unknown"}
POSES = {"frontal", "left", "right", "up", "down", "unknown"}
OCCLUSION = {"none", "glasses", "mask", "other", "unknown"}
PID_RE = re.compile(r"^P\d{2,3}$")
SELF_RE = re.compile(r"^SELF-(P\d{2,3})$")          # own images, e.g. SELF-P01
PUBLIC_RE = re.compile(r"^PUBLIC-[A-Z0-9_]+$")      # public dataset, e.g. PUBLIC-LFW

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
        cr = r["consent_ref"]
        m = SELF_RE.match(cr)
        if m:
            if m.group(1) != r["participant_id"]: bad("SELF- consent_ref must name the same participant_id")
        elif not PUBLIC_RE.match(cr): bad("consent_ref must be SELF-Pxx (own images) or PUBLIC-<DATASET>")
        if PUBLIC_RE.match(cr) and r["capture_type"] != "bona_fide": bad("public-dataset rows cannot be attacks")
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

    kinds = defaultdict(set)                               # one participant is own OR public, never both
    for r in rows: kinds[r["participant_id"]].add("own" if r["consent_ref"].startswith("SELF-") else "public")
    for pid, k in kinds.items():
        if len(k) > 1: errors.append(f"{pid} has both SELF- and PUBLIC- rows")

    # actual counts (real captures only; edited copies excluded)
    real = [r for r in rows if not (r.get("derived_from") or "")]
    own = [r for r in real if r["consent_ref"].startswith("SELF-")]
    pub = [r for r in real if r["consent_ref"].startswith("PUBLIC-")]
    fmt = lambda d: f"min {min(d.values())}, median {statistics.median(d.values())}, max {max(d.values())}" if d else "n/a"

    def stats(rs):
        pids = {r["participant_id"] for r in rs}
        enrolled = {r["participant_id"] for r in rs if r["split"] == "enroll"}
        bf = [r for r in rs if r["capture_type"] == "bona_fide"]
        n_enr = {p: sum(1 for r in bf if r["participant_id"] == p and r["split"] == "enroll") for p in enrolled}
        n_ses = {p: len({r["session_id"] for r in bf if r["participant_id"] == p and r["split"] != "enroll"}) for p in enrolled}
        n_vt = {p: sum(1 for r in bf if r["participant_id"] == p and r["split"] != "enroll") for p in enrolled}
        spoof = defaultdict(int)
        for r in rs:
            if r["capture_type"] == "attack": spoof[r["attack_type"]] += 1
        return pids, enrolled, n_enr, n_ses, n_vt, spoof

    print(f"manifest rows: {len(rows)} (edited copies: {len(rows) - len(real)})")
    o_pids, o_enr, o_nenr, o_nses, _, o_spoof = stats(own)
    print(f"\nOWN images (SELF-): {len(own)} rows")
    print(f" identities: {len(o_pids)} | enrolled: {len(o_enr)}")
    print(f" enroll images per enrolled identity: {fmt(o_nenr)}")
    print(f" real val+test sessions (bona fide) per enrolled identity: {fmt(o_nses)} | target {TARGETS['test sessions per enrolled identity']}")
    print(f" spoof samples: {sum(o_spoof.values())} {dict(o_spoof)} | target {TARGETS['spoof samples total']}")
    p_pids, p_enr, p_nenr, _, p_nvt, p_spoof = stats(pub)
    print(f"\nPUBLIC images (PUBLIC-): {len(pub)} rows")
    print(f" identities: {len(p_pids)} | known (enrolled): {len(p_enr)} | unknown (never enrolled): {len(p_pids - p_enr)}")
    print(f" enroll images per known identity: {fmt(p_nenr)}")
    print(f" val+test images per known identity: {fmt(p_nvt)}  (one session_id per web photo, NOT real capture sessions)")
    print("\nALL vs TARGET (targets are not results; public people are web photos, not a consented class)")
    a_pids = o_pids | p_pids
    a_enr = o_enr | p_enr
    print(f" identities: {len(a_pids)} | target {TARGETS['identities']}")
    print(f" unknown identities (no enrollment): {len(a_pids - a_enr)} | target {TARGETS['unknown identities']}")
    print(f" enroll images per enrolled identity: {fmt({**o_nenr, **p_nenr})} | target {TARGETS['enroll per identity']}")
    if errors:
        print(f"\n{len(errors)} PROBLEM(S):")
        for e in errors[:50]: print(" -", e)
        return 1
    print("\nno problems found (columns, values, hashes, session separation)")
    return 0


if __name__ == "__main__":
    sys.exit(main())