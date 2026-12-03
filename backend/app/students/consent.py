"""Consent rules (docs/design/04 and 05). Enrollment in Milestone 4 must call has_valid_consent first."""
from datetime import datetime, timezone

from ..db import get_db


def today_utc() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def consent_status(student_id: str) -> str:
    """none | granted | withdrawn | expired, from the student's latest consent record."""
    row = get_db().execute("SELECT status, retention_until FROM consents WHERE student_id = ? ORDER BY id DESC LIMIT 1",
                           (student_id,)).fetchone()
    if row is None:
        return "none"
    if row["status"] != "granted":
        return row["status"]
    if row["retention_until"] and row["retention_until"] < today_utc():
        return "expired"
    return "granted"


def has_valid_consent(student_id: str) -> bool:
    student = get_db().execute("SELECT is_active FROM students WHERE id = ?", (student_id,)).fetchone()
    return bool(student and student["is_active"]) and consent_status(student_id) == "granted"