"""Server-side, single-use, expiring head-turn challenges. In memory: one local process only."""
import secrets
import time

from ..vision.liveness import new_challenge

TTL_SECONDS = 30
_store: dict = {}


def issue(user_id, session_id):
    now = time.monotonic()
    for key in [k for k, v in _store.items() if v[3] < now or v[:2] == (user_id, session_id)]:
        _store.pop(key, None)
    challenge_id, direction = secrets.token_urlsafe(24), new_challenge()
    _store[challenge_id] = (user_id, session_id, direction, now + TTL_SECONDS)
    return challenge_id, direction


def consume(challenge_id, user_id, session_id):
    """Direction, or None. Any attempt by the owner uses the challenge up."""
    item = _store.get(challenge_id)
    if item is None or item[:2] != (user_id, session_id):
        return None
    _store.pop(challenge_id, None)
    return item[2] if item[3] >= time.monotonic() else None
