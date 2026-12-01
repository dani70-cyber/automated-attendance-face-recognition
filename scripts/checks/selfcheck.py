"""Machine self-check: repeated ZIP/zlib round trips + deterministic math.

Laptop pe pehle ZIP CRC / zlib errors aaye the, ye script unko dobara pakadti hai.
Exit code 0 = sab theek, 1 = koi check fail.
"""
import hashlib
import io
import platform
import sys
import zipfile
import zlib

import numpy as np


def zip_roundtrip(rounds: int = 20, size: int = 2_000_000) -> int:
    # Seeded data -> zip -> wapas parho -> hash compare. Koi bhi error = bad.
    rng = np.random.default_rng(42)
    data = rng.integers(0, 64, size, dtype=np.uint8).tobytes()
    want = hashlib.sha256(data).hexdigest()
    bad = 0
    for _ in range(rounds):
        try:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("blob.bin", data)
            with zipfile.ZipFile(buf) as z:
                if z.testzip() is not None:
                    bad += 1
                    continue
                if hashlib.sha256(z.read("blob.bin")).hexdigest() != want:
                    bad += 1
        except (zipfile.BadZipFile, zlib.error, OSError):
            bad += 1
    return bad


def matmul_deterministic(runs: int = 5) -> bool:
    # Same input pe same result (same digest) har run mein aana chahiye
    rng = np.random.default_rng(7)
    a, b = rng.random((300, 300)), rng.random((300, 300))
    digests = {hashlib.sha256((a @ b).tobytes()).hexdigest() for _ in range(runs)}
    return len(digests) == 1


def integer_sum_exact() -> bool:
    # Sum of squares ka exact formula n(n-1)(2n-1)/6 se muqabla
    n = 1_000_000
    got = int(np.sum(np.arange(n, dtype=np.int64) ** 2))
    return got == (n - 1) * n * (2 * n - 1) // 6


def main() -> int:
    print(f"Python {sys.version.split()[0]} | {platform.platform()}")
    print(f"NumPy {np.__version__}")
    try:
        import cv2
        print(f"OpenCV {cv2.__version__}")
    except ImportError:
        print("OpenCV: NOT INSTALLED")

    bad = zip_roundtrip()
    results = {
        "zip round trips (20)": bad == 0,
        "matmul deterministic": matmul_deterministic(),
        "integer sum exact": integer_sum_exact(),
    }
    print(f"zip failures: {bad}/20")
    for name, ok in results.items():
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())