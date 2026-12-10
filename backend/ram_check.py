"""Temporary: write a pattern to 64 MiB, read it back, count wrong bytes.
Delete after use. Do not commit."""
import numpy as np

SIZE = 64 * 1024 * 1024
ROUNDS = 40
rng = np.random.default_rng(1)
bad_rounds = 0
bad_bytes = 0

for i in range(ROUNDS):
    data = rng.integers(0, 256, SIZE, dtype=np.uint8)
    copy = data.copy()
    wrong = int(np.count_nonzero(data != copy))
    if wrong:
        bad_rounds += 1
        bad_bytes += wrong
        print(f"round {i}: {wrong} wrong bytes")

print(f"rounds={ROUNDS} bad_rounds={bad_rounds} bad_bytes={bad_bytes}")