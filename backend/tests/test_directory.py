"""Students, consent, courses and class sessions: every rule has an allowed and a forbidden test."""
import pytest

from app import create_app
from app.auth import passwords as pw
from app.db import get_db, init_db
from app.students.consent import consent_status, has_valid_consent

PASSWORDS = {"boss": "admin password 1", "teach": "teacher password 1", "other": "other password 12"}
ROLES = {"boss": "admin", "teach": "teacher", "other": "teacher"}
HASHES = {name: pw.hash_password(p) for name, p in PASSWORDS.items()}      # hash once, reuse in every test
START, END = "2026-12-05T09:00:00Z", "2026-12-05T10:00:00Z"


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
    with app.app_context():
        init_db()
        for name, role in ROLES.items():
            get_db().execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", (name, HASHES[name], role))
        get_db().commit()
    return app


class Api:
    def __init__(self, app, user):
        self.client = app.test_client()
        res = self.client.post("/api/auth/login", json={"username": user, "password": PASSWORDS[user]})
        assert res.status_code == 200
        self.h = {"X-CSRF-Token": res.get_json()["csrf_token"]}

    def get(self, path): return self.client.get(path)
    def post(self, path, body=None): return self.client.post(path, json=body or {}, headers=self.h)
    def patch(self, path, body=None): return self.client.patch(path, json=body or {}, headers=self.h)


@pytest.fixture
def admin(app): return Api(app, "boss")
@pytest.fixture
def teacher(app): return Api(app, "teach")
@pytest.fixture
def other(app): return Api(app, "other")


def new_student(admin, code="S001", name="Test Student"):
    res = admin.post("/api/students", {"student_code": code, "display_name": name})
    assert res.status_code == 201
    return res.get_json()["student"]["id"]


def new_course(admin, code="CS101"):
    res = admin.post("/api/courses", {"course_code": code, "title": "Intro"})
    assert res.status_code == 201
    return res.get_json()["course"]["id"]


def new_session(who, course_id):
    res = who.post("/api/class-sessions", {"course_id": course_id, "session_date": "2026-12-05", "starts_at": START, "ends_at": END})
    assert res.status_code == 201
    return res.get_json()["class_session"]["id"]


# ---------- students ----------
def test_admin_creates_student_with_opaque_id_and_no_consent(admin):
    res = admin.post("/api/students", {"student_code": "S001", "display_name": "  Test Student "})
    s = res.get_json()["student"]
    assert res.status_code == 201 and len(s["id"]) == 36 and s["id"] != "S001"
    assert s["display_name"] == "Test Student" and s["consent_status"] == "none"


def test_student_validation_and_duplicates(admin):
    new_student(admin)
    assert admin.post("/api/students", {"student_code": "S001", "display_name": "Dup"}).status_code == 409
    for bad in ({}, {"student_code": "bad code!", "display_name": "x"}, {"student_code": "S2", "display_name": ""},
                {"student_code": "S2", "display_name": "x" * 101}, {"student_code": 5, "display_name": "x"}):
        assert admin.post("/api/students", bad).status_code == 400


def test_teacher_can_list_but_not_change_students(admin, teacher):
    sid = new_student(admin)
    assert teacher.get("/api/students").status_code == 200
    assert teacher.get(f"/api/students/{sid}").status_code == 200
    assert teacher.post("/api/students", {"student_code": "S9", "display_name": "x"}).status_code == 403
    assert teacher.patch(f"/api/students/{sid}", {"is_active": False}).status_code == 403
    assert admin.get(f"/api/students/{sid}").get_json()["student"]["is_active"] is True


def test_admin_updates_and_deactivates_student(admin):
    sid = new_student(admin)
    assert admin.patch(f"/api/students/{sid}", {"display_name": "New Name"}).get_json()["student"]["display_name"] == "New Name"
    assert admin.patch(f"/api/students/{sid}", {"is_active": False}).get_json()["student"]["is_active"] is False
    assert admin.patch(f"/api/students/{sid}", {"is_active": "no"}).status_code == 400
    assert admin.patch(f"/api/students/{sid}", {}).status_code == 400
    assert admin.patch("/api/students/missing", {"is_active": False}).status_code == 404


def test_student_requests_need_login_and_csrf(app, admin):
    assert app.test_client().get("/api/students").status_code == 401
    assert admin.client.post("/api/students", json={"student_code": "S1", "display_name": "x"}).status_code == 403


# ---------- consent ----------
def test_grant_consent_makes_it_valid(app, admin):
    sid = new_student(admin)
    assert admin.post(f"/api/students/{sid}/consents", {"consent_version": "v1", "retention_until": "2099-01-01"}).status_code == 201
    assert admin.get(f"/api/students/{sid}").get_json()["student"]["consent_status"] == "granted"
    with app.app_context():
        assert has_valid_consent(sid) is True


def test_no_consent_means_not_valid(app, admin):
    sid = new_student(admin)
    with app.app_context():
        assert consent_status(sid) == "none" and has_valid_consent(sid) is False
        assert has_valid_consent("missing-id") is False


def test_teacher_cannot_record_or_read_consents(admin, teacher):
    sid = new_student(admin)
    assert teacher.post(f"/api/students/{sid}/consents", {"consent_version": "v1"}).status_code == 403
    assert teacher.get(f"/api/students/{sid}/consents").status_code == 403
    assert teacher.post(f"/api/students/{sid}/consents/withdraw").status_code == 403
    assert admin.get(f"/api/students/{sid}").get_json()["student"]["consent_status"] == "none"


def test_consent_input_rules(admin):
    sid = new_student(admin)
    assert admin.post(f"/api/students/{sid}/consents", {}).status_code == 400
    assert admin.post(f"/api/students/{sid}/consents", {"consent_version": "v1", "retention_until": "2020-01-01"}).status_code == 400
    assert admin.post(f"/api/students/{sid}/consents", {"consent_version": "v1", "retention_until": "soon"}).status_code == 400
    assert admin.post("/api/students/missing/consents", {"consent_version": "v1"}).status_code == 404
    assert admin.post(f"/api/students/{sid}/consents", {"consent_version": "v1"}).status_code == 201
    assert admin.post(f"/api/students/{sid}/consents", {"consent_version": "v1"}).status_code == 409   # already granted


def test_withdrawal_blocks_use_and_disables_templates(app, admin):
    sid = new_student(admin)
    admin.post(f"/api/students/{sid}/consents", {"consent_version": "v1"})
    with app.app_context():
        get_db().execute("INSERT INTO biometric_templates (student_id, algorithm, model_version, encrypted_embedding, nonce, key_version) "
                         "VALUES (?, 'sface', 'v1', x'00', ?, 'k1')", (sid, b"n" * 12))
        get_db().commit()
    res = admin.post(f"/api/students/{sid}/consents/withdraw")
    assert res.status_code == 200 and res.get_json()["consent_status"] == "withdrawn" and res.get_json()["templates_disabled"] == 1
    with app.app_context():
        assert has_valid_consent(sid) is False
        assert get_db().execute("SELECT disabled_at FROM biometric_templates").fetchone()[0] is not None
    assert admin.post(f"/api/students/{sid}/consents/withdraw").status_code == 409                # nothing left to withdraw
    assert admin.post(f"/api/students/{sid}/consents", {"consent_version": "v2"}).status_code == 201   # fresh consent allowed


def test_expired_retention_and_inactive_student_are_not_valid(app, admin):
    sid = new_student(admin)
    with app.app_context():
        get_db().execute("INSERT INTO consents (student_id, consent_version, status, consented_at, retention_until) "
                         "VALUES (?, 'v1', 'granted', '2026-01-01T00:00:00Z', '2026-01-02')", (sid,))
        get_db().commit()
        assert consent_status(sid) == "expired" and has_valid_consent(sid) is False
    sid2 = new_student(admin, "S002")
    admin.post(f"/api/students/{sid2}/consents", {"consent_version": "v1"})
    admin.patch(f"/api/students/{sid2}", {"is_active": False})
    with app.app_context():
        assert consent_status(sid2) == "granted" and has_valid_consent(sid2) is False


# ---------- courses ----------
def test_admin_manages_courses_teacher_only_reads(admin, teacher):
    cid = new_course(admin)
    assert admin.post("/api/courses", {"course_code": "CS101", "title": "Dup"}).status_code == 409
    assert admin.post("/api/courses", {"course_code": "bad code", "title": "x"}).status_code == 400
    assert admin.patch(f"/api/courses/{cid}", {"title": "Renamed"}).get_json()["course"]["title"] == "Renamed"
    assert admin.patch("/api/courses/999", {"title": "x"}).status_code == 404
    assert teacher.get("/api/courses").status_code == 200
    assert teacher.post("/api/courses", {"course_code": "X1", "title": "x"}).status_code == 403
    assert teacher.patch(f"/api/courses/{cid}", {"title": "Hacked"}).status_code == 403
    assert admin.get("/api/courses").get_json()["courses"][0]["title"] == "Renamed"


# ---------- class sessions ----------
def test_teacher_creates_session_with_validation(admin, teacher):
    cid = new_course(admin)
    sess = teacher.post("/api/class-sessions", {"course_id": cid, "session_date": "2026-12-05", "starts_at": START, "ends_at": END})
    assert sess.status_code == 201 and sess.get_json()["class_session"]["status"] == "scheduled"
    base = {"course_id": cid, "session_date": "2026-12-05", "starts_at": START, "ends_at": END}
    for patch in ({"ends_at": START}, {"starts_at": "tomorrow"}, {"session_date": "05/12/2026"}, {"course_id": 999}, {"course_id": "1"}):
        assert teacher.post("/api/class-sessions", {**base, **patch}).status_code == 400
    admin.patch(f"/api/courses/{cid}", {"is_active": False})
    assert teacher.post("/api/class-sessions", base).status_code == 400                         # inactive course


def test_teacher_changes_only_own_sessions(admin, teacher, other):
    cid = new_course(admin)
    sid = new_session(teacher, cid)
    assert other.patch(f"/api/class-sessions/{sid}", {"status": "open"}).status_code == 403    # another teacher
    assert teacher.patch(f"/api/class-sessions/{sid}", {"status": "open"}).get_json()["class_session"]["status"] == "open"
    assert admin.patch(f"/api/class-sessions/{sid}", {"status": "closed"}).status_code == 200  # admin may change any
    assert other.get("/api/class-sessions").status_code == 200                                   # everyone can list


def test_session_status_rules(admin, teacher):
    sid = new_session(teacher, new_course(admin))
    path = f"/api/class-sessions/{sid}"
    assert teacher.patch(path, {"status": "bogus"}).status_code == 400
    assert teacher.patch(path, {"status": "scheduled"}).status_code == 409
    assert teacher.patch(path, {"status": "open"}).status_code == 200
    assert teacher.patch(path, {"status": "closed"}).status_code == 200
    assert teacher.patch(path, {"status": "open"}).status_code == 409                            # closed is final
    assert teacher.patch("/api/class-sessions/999", {"status": "open"}).status_code == 404


def test_session_list_filters_by_course(admin, teacher):
    c1, c2 = new_course(admin, "A1"), new_course(admin, "B1")
    new_session(teacher, c1)
    new_session(teacher, c2)
    assert len(teacher.get("/api/class-sessions").get_json()["class_sessions"]) == 2
    only = teacher.get(f"/api/class-sessions?course_id={c1}").get_json()["class_sessions"]
    assert len(only) == 1 and only[0]["course_code"] == "A1"


# ---------- audit ----------
def test_audit_has_events_without_personal_details(app, admin):
    sid = new_student(admin, "S777", "Secret Name")
    admin.post(f"/api/students/{sid}/consents", {"consent_version": "v1"})
    with app.app_context():
        events = [dict(r) for r in get_db().execute("SELECT * FROM audit_events WHERE action LIKE 'student.%' OR action LIKE 'consent.%'")]
    assert {e["action"] for e in events} == {"student.create", "consent.grant"}
    assert "Secret Name" not in str(events) and "S777" not in str(events)