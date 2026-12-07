"""Add public LFW identities to the local manifest (docs/design/07; Section 2 "Data decisions").
Reads ONLY the extracted LFW folder. Picks KNOWN identities (many photos: enroll/val/test)
and UNKNOWN identities (few photos, never enrolled: half in val, half in test), with a
fixed random seed. Copies the chosen photos to pseudonymous paths (no names in the manifest),
writes the name map to a local git-ignored file, appends rows to the manifest.
LFW is for offline evaluation scripts only, never for the app database.
Usage (look first, nothing is written):
  python scripts/dataset/add_lfw.py --dry-run
Then run without --dry-run to write."""
import argparse
import csv
import json
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifest_check as mc  # shares COLUMNS and sha256_of

IMG_EXT = {".jpg", ".jpeg", ".png"}
CONSENT_REF = "PUBLIC-LFW"


def scan(lfw_root):
    """name -> sorted list of image paths (sorted so the result does not depend on the OS)."""
    people = {}
    for d in sorted(p for p in lfw_root.iterdir() if p.is_dir()):
        imgs = sorted(f for f in d.iterdir() if f.suffix.lower() in IMG_EXT)
        if imgs:
            people[d.name] = imgs
    return people


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lfw-root", default="data/private/lfw/lfw")
    ap.add_argument("--root", default="data/private", help="dataset root (manifest paths are relative to it)")
    ap.add_argument("--manifest", default="data/private/manifest.csv")
    ap.add_argument("--known", type=int, default=40, help="number of known identities")
    ap.add_argument("--unknown", type=int, default=20, help="number of unknown identities")
    ap.add_argument("--enroll", type=int, default=10, help="enroll images per known identity")
    ap.add_argument("--val", type=int, default=4, help="val images per known identity")
    ap.add_argument("--test", type=int, default=4, help="test images per known identity")
    ap.add_argument("--unknown-max-images", type=int, default=5,
                    help="unknown identities are picked from people with 1..N images")
    ap.add_argument("--first-id", type=int, default=2, help="first participant number (P01 is the user)")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    a = ap.parse_args()

    lfw_root, root, man = Path(a.lfw_root), Path(a.root), Path(a.manifest)
    if not lfw_root.is_dir():
        print(f"LFW folder not found: {lfw_root}")
        return 1
    people = scan(lfw_root)
    per_known = a.enroll + a.val + a.test
    known_pool = sorted(n for n, f in people.items() if len(f) >= per_known)
    unk_pool = sorted(n for n, f in people.items() if 1 <= len(f) <= a.unknown_max_images)

    print(f"LFW scan: {len(people)} identities, {sum(len(f) for f in people.values())} images")
    print(f" identities with >= {per_known} images (enroll {a.enroll} + val {a.val} + test {a.test}): {len(known_pool)}")
    for t in (13, 15, 20, 30, 50):
        print(f"   with >= {t} images: {sum(1 for f in people.values() if len(f) >= t)}")
    print(f" identities with 1..{a.unknown_max_images} images (unknown pool): {len(unk_pool)}")
    if a.known > len(known_pool) or a.unknown > len(unk_pool):
        print(f"not enough identities for --known {a.known} / --unknown {a.unknown}; change the numbers")
        return 1

    rng = random.Random(a.seed)
    known = rng.sample(known_pool, a.known)
    unknown = rng.sample(unk_pool, a.unknown)
    half = a.unknown // 2
    plan = []  # (participant_id, name, role, [(split, image_path)])
    n = a.first_id
    for name in known:
        imgs = people[name][:]
        rng.shuffle(imgs)
        parts = ([("enroll", p) for p in imgs[:a.enroll]]
                 + [("val", p) for p in imgs[a.enroll:a.enroll + a.val]]
                 + [("test", p) for p in imgs[a.enroll + a.val:per_known]])
        plan.append((f"P{n:02d}", name, "known", parts))
        n += 1
    for i, name in enumerate(unknown):
        split = "val" if i < half else "test"
        plan.append((f"P{n:02d}", name, "unknown", [(split, p) for p in people[name]]))
        n += 1

    tot = {s: 0 for s in ("enroll", "val", "test")}
    for _, _, _, parts in plan:
        for s, _ in parts:
            tot[s] += 1
    print(f"\nPLAN (seed {a.seed}): {a.known} known + {a.unknown} unknown = {len(plan)} identities, "
          f"{sum(tot.values())} images; enroll {tot['enroll']}, val {tot['val']}, test {tot['test']}")
    print(f" participant ids P{a.first_id:02d} to {plan[-1][0]}")
    if a.dry_run:
        print("dry run: nothing written")
        return 0

    # safety: do not add twice
    if not man.is_file():
        print(f"manifest not found: {man} (create the header-only file first)")
        return 1
    with open(man, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        header = rd.fieldnames or []
        existing = list(rd)
    if header[:len(mc.COLUMNS)] != mc.COLUMNS:
        print(f"manifest header mismatch: {header}")
        return 1
    if any(r["consent_ref"].startswith("PUBLIC-") for r in existing):
        print("manifest already has PUBLIC rows; refusing to add again (delete them by hand first)")
        return 1
    used = {r["participant_id"] for r in existing}
    clash = used & {p for p, _, _, _ in plan}
    if clash:
        print(f"participant ids already in the manifest: {sorted(clash)}; use --first-id")
        return 1
    out_dir = root / "public_set"
    if out_dir.exists() and any(out_dir.iterdir()):
        print(f"{out_dir} is not empty; refusing to overwrite")
        return 1

    rows, idmap = [], []
    for pid, name, role, parts in plan:
        dest = out_dir / pid
        dest.mkdir(parents=True, exist_ok=True)
        for k, (split, src) in enumerate(parts, start=1):
            sid = f"{pid}-{k:03d}"
            dst = dest / f"{sid}{src.suffix.lower()}"
            shutil.copyfile(src, dst)
            if mc.sha256_of(src) != mc.sha256_of(dst):
                print(f"copy check failed for {src}")
                return 1
            row = {c: "" for c in header}
            row.update(sample_id=sid, participant_id=pid, split=split, session_id=f"S-{sid}",
                       capture_type="bona_fide", attack_type="", lighting="unknown", pose="unknown",
                       occlusion="unknown", consent_ref=CONSENT_REF,
                       relative_path=dst.relative_to(root).as_posix(), sha256=mc.sha256_of(dst))
            rows.append(row)
        idmap.append({"participant_id": pid, "lfw_name": name, "role": role, "images": len(parts)})

    # local name map and run record (git-ignored folder data/private)
    with open(root / "lfw_id_map.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["participant_id", "lfw_name", "role", "images"])
        w.writeheader()
        w.writerows(idmap)
    with open(root / "lfw_selection.json", "w", encoding="utf-8") as f:
        json.dump({"seed": a.seed, "known": a.known, "unknown": a.unknown, "enroll": a.enroll,
                   "val": a.val, "test": a.test, "unknown_max_images": a.unknown_max_images,
                   "first_id": a.first_id, "lfw_identities": len(people),
                   "lfw_images": sum(len(v) for v in people.values()), "rows": len(rows)}, f, indent=1)

    raw = man.read_bytes()
    with open(man, "a", newline="", encoding="utf-8") as f:
        if raw and not raw.endswith(b"\n"):
            f.write("\r\n")
        csv.DictWriter(f, fieldnames=header, restval="").writerows(rows)
    print(f"\nwrote {len(rows)} manifest rows, copied images to {out_dir}, name map {root / 'lfw_id_map.csv'}")
    print("next: python scripts/dataset/manifest_check.py data/private/manifest.csv --root data/private")
    return 0


if __name__ == "__main__":
    sys.exit(main())