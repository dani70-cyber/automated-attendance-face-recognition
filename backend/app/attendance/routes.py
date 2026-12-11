"""Enrollment and face attendance API. Frames are processed in memory and never stored."""
import csv
import io
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from flask import Blueprint, Response, current_app, g, jsonify, request

from .. import audit
from ..auth.guards import role_required
from ..db import get_db
from ..vision import crypto
from ..vision.enroll import ConsentRequired, NotEnoughGoodImages, enroll_student, load_gallery
from . import challenges
from .policy import MAX_FRAMES, evaluate

attendance_bp = Blueprint("attendance", __name__)


class BadUpload(ValueError):
    pass


def _recognizer():
    ext = current_app.extensions
    if "recognizer" not in ext:
        from .recognizer import Recognizer
        ext["recognizer"] = Recognizer(current_app.config.get("MODELS_DIR")
                                       or Path(current_app.root_path).parents[1] / "models")
    return ext["recognizer"]


def _images(max_count):
    files = request.files.getlist("frames")
    if not 0 < len(files) <= max_count:
        raise BadUpload
    images = []
    for f in files:
        data = f.read()
        if not data.startswith((b"\xff\xd8\xff", b"\x89PNG")):
            raise BadUpload
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is None or max(img.shape[:2]) > 1920:
            raise BadUpload
        images.append(img)
    return images


@attendance_bp.errorhandler(BadUpload)
def _bad_upload(_exc):
    return jsonify(error="invalid frames"), 400


@attendance_bp.errorhandler(FileNotFoundError)
@attendance_bp.errorhandler(crypto.TemplateKeyError)
@attendance_bp.errorhandler(crypto.TemplateDecryptError)
def _not_ready(exc):
    current_app.logger.error("recognition unavailable: %s", type(exc).__name__)
    return jsonify(error="recognition is not available"), 503


@attendance_bp.post("/students/<student_id>/enrollment")
@role_required("admin")
def enroll(student_id):
    key = crypto.load_key()
    try:
        result = enroll_student(student_id, _images(10), _recognizer().engine, key, g.user["user_id"])
    except ConsentRequired:
        return jsonify(error="valid consent is required"), 409
    except NotEnoughGoodImages as exc:
        return jsonify(error="not enough good images", accepted=exc.accepted), 422
    return jsonify(stored=result["stored"], rejected=len(result["rejected"])), 201


def _open_session(session_id):
    row = get_db().execute("SELECT status, created_by FROM class_sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        return jsonify(error="not found"), 404
    if g.user["role"] != "admin" and row["created_by"] != g.user["user_id"]:
        return jsonify(error="forbidden"), 403
    if row["status"] != "open":
        return jsonify(error="class session is not open"), 409
    return None


@attendance_bp.post("/class-sessions/<int:session_id>/challenge")
@role_required("admin", "teacher")
def challenge(session_id):
    if problem := _open_session(session_id):
        return problem
    challenge_id, direction = challenges.issue(g.user["user_id"], session_id)
    return jsonify(challenge_id=challenge_id, direction=direction, expires_in=challenges.TTL_SECONDS), 201


@attendance_bp.post("/class-sessions/<int:session_id>/attendance")
@role_required("admin", "teacher")
def mark(session_id):
    if problem := _open_session(session_id):
        return problem
    direction = challenges.consume(request.form.get("challenge_id", ""), g.user["user_id"], session_id)
    if direction is None:
        return jsonify(error="challenge is invalid or expired"), 400
    images = _images(MAX_FRAMES)
    key, rec = crypto.load_key(), _recognizer()
    # The threshold was measured for one model version only
    if rec.engine.model_version != current_app.config["MATCH_MODEL_VERSION"]:
        return jsonify(error="recognition is not available"), 503
    out = evaluate([rec.observe(i) for i in images], direction,
                   load_gallery(key, rec.engine.model_version), current_app.config["MATCH_THRESHOLD"],
                   current_app.config["TEXTURE_MIN_HF_RATIO"])
    db, user = get_db(), g.user["user_id"]

    if out.action == "mark":
        try:
            with db:
                cur = db.execute(
                    "INSERT INTO attendance_records (student_id, class_session_id, status, marked_at, method, "
                    "decision_reference, created_by) SELECT ?, id, 'present', ?, 'face', ?, ? "
                    "FROM class_sessions WHERE id = ? AND status = 'open'",
                    (out.student_id, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     uuid.uuid4().hex, user, session_id))
        except sqlite3.IntegrityError:
            return jsonify(result="duplicate", reason="already_marked"), 409
        if cur.rowcount != 1:
            return jsonify(error="class session is not open"), 409
    elif out.action == "review":
        with db:
            db.execute("INSERT INTO review_cases (student_id, class_session_id, reason_code, confidence_metadata) "
                       "VALUES (?, ?, ?, ?)", (out.student_id, session_id, out.reason,
                                               None if out.score is None else f"similarity={out.score:.4f}"))
    audit.record("attendance.face", out.action, user, "class_session", session_id, out.reason)

    body = {"result": out.action, "reason": out.reason}
    if out.action == "mark":
        row = db.execute("SELECT student_code, display_name FROM students WHERE id = ?", (out.student_id,)).fetchone()
        body["student"] = dict(row)
    return jsonify(body), 201 if out.action == "mark" else 200


_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def csv_safe(value):
    """Stop spreadsheet formula injection: a cell starting with = + - @ is prefixed with '."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA_START) else text


@attendance_bp.get("/class-sessions/<int:session_id>/attendance.csv")
@role_required("admin", "teacher")
def export_csv(session_id):
    db = get_db()
    row = db.execute("SELECT created_by FROM class_sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        return jsonify(error="not found"), 404
    if g.user["role"] != "admin" and row["created_by"] != g.user["user_id"]:
        return jsonify(error="forbidden"), 403

    records = db.execute(
        "SELECT s.student_code, s.display_name, a.status, a.method, a.marked_at "
        "FROM attendance_records a JOIN students s ON s.id = a.student_id "
        "WHERE a.class_session_id = ? ORDER BY s.student_code", (session_id,)).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["student_code", "display_name", "status", "method", "marked_at"])
    for r in records:
        writer.writerow([csv_safe(v) for v in r])

    audit.record("attendance.export", "ok", g.user["user_id"], "class_session", session_id, "csv")
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="attendance_session_{session_id}.csv"'})
