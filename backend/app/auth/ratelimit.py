"""Modest login backoff: too many recent failures for one username block further attempts for a while.
In memory, so it resets when the server restarts (acceptable for a single local instance)."""
import time


class LoginLimiter:
    def __init__(self, max_failures: int = 5, window_seconds: int = 900):
        self.max_failures, self.window = max_failures, window_seconds
        self._fails: dict[str, list[float]] = {}

    def _recent(self, key: str) -> list[float]:
        now = time.monotonic()
        recent = [t for t in self._fails.get(key, []) if now - t < self.window]
        if recent:
            self._fails[key] = recent
        else:
            self._fails.pop(key, None)
        return recent

    def blocked(self, key: str) -> bool:
        return len(self._recent(key)) >= self.max_failures

    def retry_after(self, key: str) -> int:
        recent = self._recent(key)
        return max(1, int(self.window - (time.monotonic() - recent[0]))) if recent else 1

    def fail(self, key: str) -> None:
        if len(self._fails) > 1000:                  # keep memory bounded
            for k in list(self._fails):
                self._recent(k)
        self._fails.setdefault(key, []).append(time.monotonic())

    def clear(self, key: str) -> None:
        self._fails.pop(key, None)