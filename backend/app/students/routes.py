import sqlite3
import uuid

from flask import Blueprint, g, jsonify

from .. import audit
from ..auth.guards import role_required
from ..db import get_db
from ..validation import CODE_RE, clean_text, json_body, parse_date
from .consent import consent_status, today_utc

students_bp = Blueprint("students", __name__)


def _student_json(row) -> dict:
    return {"id": row["id"], "student_code": row["student_code"], "display_name": row["display_name"],
            "is_active": bool(row["is_active"]), "consent_status": consent_status(row["id"])}


def _find(student_id):
    return get_db().execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()


@students_bp.get("/students")
@role_required("admin", "teacher")
def list_students():
    rows = get_db().execute("SELECT * FROM students ORDER BY student_code").fetchall()
    return jsonify(students=[_student_json(r) for r in rows])


@students_bp.get("/students/<student_id>")
@role_required("admin", "teacher")
def get_student(student_id):
    row = _find(student_id)
    return (jsonify(student=_student_json(row)), 200) if row else (jsonify(error="not found"), 404)


@students_bp.post("/students")
@role_required("admin")
def create_student():
    data = json_body()
    code = data.get("student_code")
    name = clean_text(data.get("display_name"), 100)
    if not (isinstance(code, str) and CODE_RE.match(code.strip())) or name is None:
        return jsonify(error="student_code (letters, digits, _ -, up to 32) and display_name (up to 100) are required"), 400
    student_id = str(uuid.uuid4())            # opaque ID: the vision pipeline never sees the code or name
    try:
        get_db().execute("INSERT INTO students (id, student_code, display_name) VALUES (?, ?, ?)",
                         (student_id, code.strip(), name))
        get_db().commit()
    except sqlite3.IntegrityError:
        return jsonify(error="student_code already exists"), 409
    audit.record("student.create", "success", g.user["user_id"], "student", student_id)
    return jsonify(student=_student_json(_find(student_id))), 201


@students_bp.patch("/students/<student_id>")
@role_required("admin")
def update_student(student_id):
    if _find(student_id) is None:
        return jsonify(error="not found"), 404
    data = json_body()
    changes = {}
    if "display_name" in data:
        changes["display_name"] = clean_text(data["display_name"], 100)
        if changes["display_name"] is None:
            return jsonify(error="display_name must be 1-100 characters"), 400
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify(error="is_active must be true or false"), 400
        changes["is_active"] = int(data["is_active"])
    if not changes:
        return jsonify(error="nothing to update"), 400
    sets = ", ".join(f"{col} = ?" for col in changes)                      # column names come from the code above, not the client
    get_db().execute(f"UPDATE students SET {sets}, updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?",
                     (*changes.values(), student_id))
    get_db().commit()
    audit.record("student.update", "success", g.user["user_id"], "student", student_id, ",".join(changes))
    return jsonify(student=_student_json(_find(student_id)))


@students_bp.get("/students/<student_id>/consents")
@role_required("admin")
def list_consents(student_id):
    if _find(student_id) is None:
        return jsonify(error="not found"), 404
    rows = get_db().execute("SELECT id, consent_version, status, consented_at, withdrawn_at, retention_until "
                            "FROM consents WHERE student_id = ? ORDER BY id", (student_id,)).fetchall()
    return jsonify(consents=[dict(r) for r in rows])


@students_bp.post("/students/<student_id>/consents")
@role_required("admin")
def grant_consent(student_id):
    if _find(student_id) is None:
        return jsonify(error="not found"), 404
    data = json_body()
    version = clean_text(data.get("consent_version"), 32)
    retention = data.get("retention_until")
    if version is None:
        return jsonify(error="consent_version is required (up to 32 characters)"), 400
    if retention is not None:
        parsed = parse_date(retention)
        if parsed is None or parsed.isoformat() < today_utc():
            return jsonify(error="retention_until must be a future date, YYYY-MM-DD"), 400
        retention = parsed.isoformat()
    if consent_status(student_id) == "granted":
        return jsonify(error="consent is already granted"), 409
    cur = get_db().execute(
        "INSERT INTO consents (student_id, consent_version, status, consented_at, retention_until, recorded_by) "
        "VALUES (?, ?, 'granted', strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), ?, ?)",
        (student_id, version, retention, g.user["user_id"]))
    get_db().commit()
    audit.record("consent.grant", "success", g.user["user_id"], "consent", cur.lastrowid, f"version={version}")
    return jsonify(consent_status=consent_status(student_id)), 201


@students_bp.post("/students/<student_id>/consents/withdraw")
@role_required("admin")
def withdraw_consent(student_id):
    if _find(student_id) is None:
        return jsonify(error="not found"), 404
    db = get_db()
    row = db.execute("SELECT id FROM consents WHERE student_id = ? AND status = 'granted' ORDER BY id DESC LIMIT 1",
                     (student_id,)).fetchone()
    if row is None:
        return jsonify(error="no granted consent to withdraw"), 409
    now = "strftime('%Y-%m-%dT%H:%M:%SZ', 'now')"
    db.execute(f"UPDATE consents SET status = 'withdrawn', withdrawn_at = {now} WHERE id = ?", (row["id"],))
    # withdrawal must stop recognition immediately (04, section 6): disable every active template
    disabled = db.execute(f"UPDATE biometric_templates SET disabled_at = {now} WHERE student_id = ? AND disabled_at IS NULL",
                          (student_id,)).rowcount
    db.commit()
    audit.record("consent.withdraw", "success", g.user["user_id"], "consent", row["id"], f"templates_disabled={disabled}")
    return jsonify(consent_status=consent_status(student_id), templates_disabled=disabled)