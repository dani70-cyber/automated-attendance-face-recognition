"""Server-side sessions: random token in an HttpOnly cookie; only its SHA-256 is stored."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app

from ..db import get_db

COOKIE_NAME = "attendance_sid"
DEFAULT_IDLE_MINUTES = 30        # PROPOSAL
DEFAULT_ABSOLUTE_HOURS = 8       # PROPOSAL


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:                      # fixed-width text, so string comparison orders correctly
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def absolute_seconds() -> int:
    return int(current_app.config.get("SESSION_ABSOLUTE_HOURS", DEFAULT_ABSOLUTE_HOURS) * 3600)


def create_session(user_id: int):
    db, now = get_db(), _now()
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (_iso(now),))          # tidy expired rows
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions (id, user_id, csrf_token, created_at, last_seen_at, expires_at) "
               "VALUES (?, ?, ?, ?, ?, ?)",
               (_hash(token), user_id, csrf, _iso(now), _iso(now), _iso(now + timedelta(seconds=absolute_seconds()))))
    db.commit()
    return token, csrf


def load_session(token: str):
    """Return the session row (with user fields) or None. Inactive users never pass."""
    db, now = get_db(), _now()
    row = db.execute(
        "SELECT s.id AS sid, s.csrf_token, s.last_seen_at, s.expires_at, u.id AS user_id, u.username, u.role "
        "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.id = ? AND u.is_active = 1",
        (_hash(token),)).fetchone()
    if row is None:
        return None
    idle = timedelta(minutes=current_app.config.get("SESSION_IDLE_MINUTES", DEFAULT_IDLE_MINUTES))
    if row["expires_at"] <= _iso(now) or row["last_seen_at"] < _iso(now - idle):
        destroy_session(token)
        return None
    db.execute("UPDATE sessions SET last_seen_at = ? WHERE id = ?", (_iso(now), row["sid"]))
    db.commit()
    return row


def destroy_session(token: str) -> None:
    get_db().execute("DELETE FROM sessions WHERE id = ?", (_hash(token),))
    get_db().commit()