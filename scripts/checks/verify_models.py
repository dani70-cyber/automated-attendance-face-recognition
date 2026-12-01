"""Models ka SHA-256 verify karta hai. Models download nahi karta."""
import hashlib
import sys
from pathlib import Path

MODELS = Path(__file__).resolve().parents[2] / "models"

# Purani download script mein recorded values (official source se
# muqabla abhi baaki hai, THIRD_PARTY_NOTICES.md mein tick karna)
EXPECTED = {
    "face_detection_yunet_2023mar.onnx":
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "face_recognition_sface_2021dec.onnx":
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        # Chunks mein parho taake memory kam lage
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ok_all = True
    for name, want in EXPECTED.items():
        path = MODELS / name
        if not path.exists():
            print(f"[MISSING] {name}")
            ok_all = False
            continue
        got = sha256_file(path)
        ok = got == want
        ok_all &= ok
        print(f"[{'OK' if ok else 'MISMATCH'}] {name} ({path.stat().st_size} bytes)")
        if not ok:
            print(f"   got:      {got}\n   expected: {want}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())