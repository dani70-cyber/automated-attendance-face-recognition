import sqlite3

from flask import Blueprint, g, jsonify, request

from .. import audit
from ..auth.guards import role_required
from ..db import get_db
from ..validation import CODE_RE, clean_text, json_body, parse_date, parse_utc_ts

courses_bp = Blueprint("courses", __name__)
sessions_bp = Blueprint("class_sessions", __name__)
ALLOWED_TRANSITIONS = {("scheduled", "open"), ("open", "closed"), ("scheduled", "closed")}   # closed is final


def _course_json(row) -> dict:
    return {"id": row["id"], "course_code": row["course_code"], "title": row["title"], "is_active": bool(row["is_active"])}


@courses_bp.get("/courses")
@role_required("admin", "teacher")
def list_courses():
    rows = get_db().execute("SELECT * FROM courses ORDER BY course_code").fetchall()
    return jsonify(courses=[_course_json(r) for r in rows])


@courses_bp.post("/courses")
@role_required("admin")
def create_course():
    data = json_body()
    code, title = data.get("course_code"), clean_text(data.get("title"), 120)
    if not (isinstance(code, str) and CODE_RE.match(code.strip())) or title is None:
        return jsonify(error="course_code (letters, digits, _ -, up to 32) and title (up to 120) are required"), 400
    try:
        cur = get_db().execute("INSERT INTO courses (course_code, title) VALUES (?, ?)", (code.strip(), title))
        get_db().commit()
    except sqlite3.IntegrityError:
        return jsonify(error="course_code already exists"), 409
    audit.record("course.create", "success", g.user["user_id"], "course", cur.lastrowid)
    row = get_db().execute("SELECT * FROM courses WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(course=_course_json(row)), 201


@courses_bp.patch("/courses/<int:course_id>")
@role_required("admin")
def update_course(course_id):
    db = get_db()
    if db.execute("SELECT 1 FROM courses WHERE id = ?", (course_id,)).fetchone() is None:
        return jsonify(error="not found"), 404
    data = json_body()
    changes = {}
    if "title" in data:
        changes["title"] = clean_text(data["title"], 120)
        if changes["title"] is None:
            return jsonify(error="title must be 1-120 characters"), 400
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify(error="is_active must be true or false"), 400
        changes["is_active"] = int(data["is_active"])
    if not changes:
        return jsonify(error="nothing to update"), 400
    sets = ", ".join(f"{col} = ?" for col in changes)
    db.execute(f"UPDATE courses SET {sets} WHERE id = ?", (*changes.values(), course_id))
    db.commit()
    audit.record("course.update", "success", g.user["user_id"], "course", course_id, ",".join(changes))
    return jsonify(course=_course_json(db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()))


def _session_json(row) -> dict:
    return {k: row[k] for k in ("id", "course_id", "course_code", "session_date", "starts_at", "ends_at", "status", "created_by")}


_SESSION_SELECT = ("SELECT s.*, c.course_code FROM class_sessions s JOIN courses c ON c.id = s.course_id")


@sessions_bp.get("/class-sessions")
@role_required("admin", "teacher")
def list_sessions():
    course_id = request.args.get("course_id", type=int)
    sql, args = _SESSION_SELECT, ()
    if course_id is not None:
        sql, args = sql + " WHERE s.course_id = ?", (course_id,)
    rows = get_db().execute(sql + " ORDER BY s.starts_at", args).fetchall()
    return jsonify(class_sessions=[_session_json(r) for r in rows])


@sessions_bp.post("/class-sessions")
@role_required("admin", "teacher")
def create_session():
    data = json_body()
    course_id, day = data.get("course_id"), parse_date(data.get("session_date"))
    start, end = parse_utc_ts(data.get("starts_at")), parse_utc_ts(data.get("ends_at"))
    if not isinstance(course_id, int) or isinstance(course_id, bool) or day is None or start is None or end is None or end <= start:
        return jsonify(error="course_id, session_date (YYYY-MM-DD), starts_at and ends_at (YYYY-MM-DDTHH:MM:SSZ, end after start) are required"), 400
    db = get_db()
    if db.execute("SELECT 1 FROM courses WHERE id = ? AND is_active = 1", (course_id,)).fetchone() is None:
        return jsonify(error="unknown or inactive course"), 400
    cur = db.execute("INSERT INTO class_sessions (course_id, session_date, starts_at, ends_at, created_by) VALUES (?, ?, ?, ?, ?)",
                     (course_id, day.isoformat(), start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                      end.strftime("%Y-%m-%dT%H:%M:%SZ"), g.user["user_id"]))
    db.commit()
    audit.record("class_session.create", "success", g.user["user_id"], "class_session", cur.lastrowid)
    row = db.execute(_SESSION_SELECT + " WHERE s.id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(class_session=_session_json(row)), 201


@sessions_bp.patch("/class-sessions/<int:session_id>")
@role_required("admin", "teacher")
def update_session_status(session_id):
    db = get_db()
    row = db.execute(_SESSION_SELECT + " WHERE s.id = ?", (session_id,)).fetchone()
    if row is None:
        return jsonify(error="not found"), 404
    if g.user["role"] != "admin" and row["created_by"] != g.user["user_id"]:       # resource scope, not just role
        return jsonify(error="forbidden"), 403
    new = json_body().get("status")
    if new not in ("scheduled", "open", "closed"):
        return jsonify(error="status must be scheduled, open or closed"), 400
    if (row["status"], new) not in ALLOWED_TRANSITIONS:
        return jsonify(error=f"cannot change status from {row['status']} to {new}"), 409
    db.execute("UPDATE class_sessions SET status = ? WHERE id = ?", (new, session_id))
    db.commit()
    audit.record("class_session.status", "success", g.user["user_id"], "class_session", session_id, f"{row['status']}->{new}")
    return jsonify(class_session=_session_json(db.execute(_SESSION_SELECT + " WHERE s.id = ?", (session_id,)).fetchone()))