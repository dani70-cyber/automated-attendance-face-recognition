"""Password hashing with hashlib.scrypt (docs/design/05, section 2).
Encoded as: scrypt$N$r$p$salt_b64$hash_b64 so parameters travel with the hash and can be migrated."""
import base64
import hashlib
import hmac
import logging
import os
import re

# Work factor (PROPOSAL): about 32 MiB of memory per hash. Time it on the real laptop and log the result.
N, R, P = 2**15, 8, 1
SALT_BYTES, KEY_BYTES = 16, 32
MAXMEM = 128 * 1024 * 1024
log = logging.getLogger(__name__)
MIN_PASSWORD_LEN, MAX_PASSWORD_LEN = 12, 128   # PROPOSAL: the pack gives no policy; the cap limits abuse
USERNAME_RE = re.compile(r"^[a-z0-9_.-]{3,32}$")


def normalize_username(username: str) -> str:
    return username.strip().lower()


def validate_username(username: str) -> str | None:
    """Return an error message, or None if the (normalized) username is acceptable."""
    if not USERNAME_RE.match(username):
        return "username must be 3-32 characters: a-z, 0-9, dot, underscore or dash"
    return None


def validate_password(password: str) -> str | None:
    if not (MIN_PASSWORD_LEN <= len(password) <= MAX_PASSWORD_LEN):
        return f"password must be {MIN_PASSWORD_LEN}-{MAX_PASSWORD_LEN} characters"
    return None


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=MAXMEM, dklen=KEY_BYTES)


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def hash_password(password: str) -> str:
    salt = os.urandom(SALT_BYTES)                       # unique random salt per password
    return f"scrypt${N}${R}${P}${_b64(salt)}${_b64(_derive(password, salt, N, R, P))}"


def _parse(encoded: str):
    algo, n, r, p, salt_b64, hash_b64 = encoded.split("$")
    if algo != "scrypt":
        raise ValueError("unknown algorithm")
    return int(n), int(r), int(p), base64.b64decode(salt_b64, validate=True), base64.b64decode(hash_b64, validate=True)


def verify_password(password: str, encoded: str) -> bool:
    """Fail closed: any malformed or unsupported stored hash returns False, never raises."""
    try:
        n, r, p, salt, expected = _parse(encoded)
        if n > 2**20 or r > 32 or p > 16:               # refuse absurd stored parameters
            return False
    except (ValueError, TypeError):
        return False
    try:
        actual = _derive(password, salt, n, r, p)
    except (ValueError, TypeError, MemoryError) as exc:
        # Still fails closed, but visibly: otherwise a scrypt error looks like a wrong password
        log.warning("scrypt failed: %s: %s", type(exc).__name__, exc)
        return False
    return hmac.compare_digest(actual, expected)        # constant-time comparison


def needs_rehash(encoded: str) -> bool:
    """True if the stored hash uses older parameters (migrate after a successful login)."""
    try:
        n, r, p, _salt, _hash = _parse(encoded)
    except (ValueError, TypeError):
        return True
    return (n, r, p) != (N, R, P)