"""Add the user's own captures (participant P01) to the manifest.
Reads data/private/own_raw/ (folder layout below), copies files to data/private/own/,
hashes them and appends rows with consent_ref SELF-P01. Labels come from folder and file names.
  own_raw/enroll/E1_normal/<pose>_NN.jpg                      enrollment stills
  own_raw/val/V1_normal/stills/<pose>_NN.jpg  and  clips/*.mp4   real (bona fide) validation
  own_raw/test/T1_bright/stills|clips, T2_normal, T3_dim         real test sessions
  own_raw/test/M1_normal/stills|clips                            optional: wearing a face mask (occlusion=mask)
  own_raw/attack/phone_screen/A1_normal/*.mp4|jpg                spoofs; A1 goes to val, other sessions to test
  own_raw/attack/video_replay/A1_normal/*.mp4
Session folder name = <letter+number>_<lighting>, lighting in bright/normal/dim. <pose> in frontal/left/right/up/down.
Usage: python scripts/dataset/add_own.py --dry-run   then without --dry-run."""
import argparse
import csv
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifest_check as mc

PID, REF = "P01", "SELF-P01"
IMG = {".jpg", ".jpeg", ".png"}
VID = {".mp4", ".mov", ".webm", ".avi", ".mkv"}
SESSION_RE = re.compile(r"^([A-Z]\d+)_(bright|normal|dim)$")
SHORT = {"still": "img", "clip": "vid", "phone_screen": "ps", "video_replay": "vr"}
ATTACK_VAL_SESSIONS = {"A1"}          # attack sessions used to tune PAD thresholds; the rest are test


def collect(raw):
    """Return (items, problems). item = dict of row fields plus 'src' and 'kind'."""
    items, problems = [], []

    def add(src, split, code, light, capture, attack, occl, kind, still):
        pose = "frontal"
        if still:
            m = re.match(r"^(frontal|left|right|up|down)_", src.name)
            if not m:
                problems.append(f"{src}: still name must start with frontal_/left_/right_/up_/down_")
                return
            pose = m.group(1)
        items.append(dict(src=src, split=split, code=code, lighting=light, capture=capture,
                          attack=attack, occlusion=occl, pose=pose, kind=kind))

    def files(folder, exts):
        if not folder.is_dir():
            return []
        out = []
        for f in sorted(folder.iterdir()):
            if f.is_file():
                if f.suffix.lower() in exts:
                    out.append(f)
                else:
                    problems.append(f"{f}: unexpected file type (allowed {sorted(exts)})")
        return out

    def session(path):
        m = SESSION_RE.match(path.name)
        if not m:
            problems.append(f"{path}: session folder must look like T1_bright (letter+number_lighting)")
        return m

    for split in ("enroll", "val", "test"):
        base = raw / split
        for sdir in sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []:
            m = session(sdir)
            if not m:
                continue
            code, light = m.groups()
            occl = "mask" if code.startswith("M") else "none"
            if split == "enroll":
                for f in files(sdir, IMG):
                    add(f, split, code, light, "bona_fide", "", occl, "still", True)
            else:
                for f in files(sdir / "stills", IMG):
                    add(f, split, code, light, "bona_fide", "", occl, "still", True)
                for f in files(sdir / "clips", VID):
                    add(f, split, code, light, "bona_fide", "", occl, "clip", False)
    for atype in sorted(mc.ATTACKS):
        base = raw / "attack" / atype
        for sdir in sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []:
            m = session(sdir)
            if not m:
                continue
            code, light = m.groups()
            split = "val" if code in ATTACK_VAL_SESSIONS else "test"
            for f in files(sdir, IMG | VID):
                add(f, split, code, light, "attack", atype, "none", atype, False)
    return items, problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/private/own_raw")
    ap.add_argument("--root", default="data/private")
    ap.add_argument("--manifest", default="data/private/manifest.csv")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rebuild", action="store_true",
                    help="replace earlier SELF- rows and the copies in own/ (originals in own_raw are never touched)")
    a = ap.parse_args()
    raw, root, man = Path(a.raw), Path(a.root), Path(a.manifest)
    if not raw.is_dir():
        print(f"folder not found: {raw}")
        return 1
    items, problems = collect(raw)
    print("FOUND (split / session / type: files)")
    cnt = Counter((i["split"], i["code"], i["lighting"], i["kind"]) for i in items)
    for (split, code, light, kind), n in sorted(cnt.items()):
        print(f" {split:6} {code}_{light:6} {kind:13} {n}")
    print(f" total files: {len(items)}")
    if problems:
        print(f"\n{len(problems)} PROBLEM(S):")
        for p in problems[:50]:
            print(" -", p)
        return 1
    if not items:
        print("no files found")
        return 1
    if a.dry_run:
        print("dry run: nothing written")
        return 0

    with open(man, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        header = rd.fieldnames or []
        existing = list(rd)
    if header[:len(mc.COLUMNS)] != mc.COLUMNS:
        print(f"manifest header mismatch: {header}")
        return 1
    own_rows = [r for r in existing if r["consent_ref"].startswith("SELF-")]
    out_dir = root / "own"
    if own_rows or out_dir.exists():
        if not a.rebuild:
            print("own rows or own/ already exist; use --rebuild to replace them (originals stay in own_raw)")
            return 1
        shutil.copyfile(man, man.with_suffix(".csv.bak"))
        existing = [r for r in existing if not r["consent_ref"].startswith("SELF-")]
        if out_dir.exists():
            shutil.rmtree(out_dir)          # copies only
    rows, k = [], Counter()
    for it in items:
        key = (it["code"], SHORT[it["kind"]])
        k[key] += 1
        sid = f"{PID}-{it['code']}-{SHORT[it['kind']]}-{k[key]:03d}"
        dest = out_dir / it["split"] / f"{it['code']}_{it['lighting']}"
        dest.mkdir(parents=True, exist_ok=True)
        dst = dest / f"{sid}{it['src'].suffix.lower()}"
        shutil.copyfile(it["src"], dst)
        if mc.sha256_of(it["src"]) != mc.sha256_of(dst):
            print(f"copy check failed: {it['src']}")
            return 1
        row = {c: "" for c in header}
        row.update(sample_id=sid, participant_id=PID, split=it["split"], session_id=f"S-{it['code']}",
                   capture_type=it["capture"], attack_type=it["attack"], lighting=it["lighting"],
                   pose=it["pose"], occlusion=it["occlusion"], consent_ref=REF,
                   relative_path=dst.relative_to(root).as_posix(), sha256=mc.sha256_of(dst))
        rows.append(row)
    with open(man, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, restval="")
        w.writeheader()
        w.writerows(existing + rows)
    print(f"\nwrote {len(rows)} own rows. next: python scripts/dataset/manifest_check.py {a.manifest} --root {a.root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())