import sqlite3

import pytest

from app import create_app
from app.db import get_db, init_db

TABLES = {"users", "students", "consents", "courses", "class_sessions", "biometric_templates",
          "attendance_records", "attendance_changes", "review_cases", "audit_events"}


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
    with app.app_context():
        init_db()
    return app


@pytest.fixture
def db(app):
    with app.app_context():
        yield get_db()


def add_student(db, sid="s1", code="C1"):
    db.execute("INSERT INTO students (id, student_code, display_name) VALUES (?, ?, 'Test')", (sid, code))


def add_session(db):
    db.execute("INSERT INTO courses (course_code, title) VALUES ('CS1', 'Course')")
    db.execute("INSERT INTO class_sessions (course_id, session_date, starts_at, ends_at) "
               "VALUES (1, '2026-12-02', '2026-12-02T09:00:00Z', '2026-12-02T10:00:00Z')")


def test_all_tables_created(db):
    names = {r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert TABLES <= names


def test_init_twice_is_safe(app):
    with app.app_context():
        init_db()


def test_foreign_keys_on(db):
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_foreign_key_violation_rejected(db):
    add_session(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO attendance_records (student_id, class_session_id, status, marked_at, method) "
                   "VALUES ('missing', 1, 'present', '2026-12-02T09:05:00Z', 'face')")


def test_username_must_be_normalized_and_unique(db):
    db.execute("INSERT INTO users (username, password_hash, role) VALUES ('admin', 'x', 'admin')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO users (username, password_hash, role) VALUES ('admin', 'x', 'teacher')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO users (username, password_hash, role) VALUES ('Teacher1', 'x', 'teacher')")


def test_role_enum(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO users (username, password_hash, role) VALUES ('u', 'x', 'superuser')")


def test_duplicate_attendance_rejected(db):
    add_student(db)
    add_session(db)
    sql = ("INSERT INTO attendance_records (student_id, class_session_id, status, marked_at, method) "
           "VALUES ('s1', 1, 'present', '2026-12-02T09:05:00Z', 'face')")
    db.execute(sql)                                  # allowed use
    with pytest.raises(sqlite3.IntegrityError):      # disallowed use fails safely
        db.execute(sql)


def test_template_nonce_rules(db):
    add_student(db)
    sql = ("INSERT INTO biometric_templates (student_id, algorithm, model_version, encrypted_embedding, nonce, key_version) "
           "VALUES ('s1', 'sface', 'v1', x'00', ?, 'k1')")
    db.execute(sql, (b"a" * 12,))
    with pytest.raises(sqlite3.IntegrityError):      # same key version + same nonce
        db.execute(sql, (b"a" * 12,))
    with pytest.raises(sqlite3.IntegrityError):      # wrong nonce length
        db.execute(sql, (b"short",))


def test_withdrawn_consent_needs_timestamp(db):
    add_student(db)
    ok = ("INSERT INTO consents (student_id, consent_version, status, consented_at, withdrawn_at) "
          "VALUES ('s1', 'v1', ?, '2026-12-02T09:00:00Z', ?)")
    db.execute(ok, ("granted", None))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(ok, ("withdrawn", None))
    db.execute(ok, ("withdrawn", "2026-12-03T09:00:00Z"))


def test_health_still_works(app):
    assert app.test_client().get("/api/health").get_json()["status"] == "ok"