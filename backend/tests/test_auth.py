import pytest

from app import create_app
from app.auth import passwords as pw
from app.db import get_db, init_db

ADMIN_PW, TEACHER_PW = "admin password 1", "teacher password 1"


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO users (username, password_hash, role) VALUES ('boss', ?, 'admin')", (pw.hash_password(ADMIN_PW),))
        db.execute("INSERT INTO users (username, password_hash, role) VALUES ('teach', ?, 'teacher')", (pw.hash_password(TEACHER_PW),))
        db.execute("INSERT INTO users (username, password_hash, role, is_active) VALUES ('gone', ?, 'teacher', 0)", (pw.hash_password(TEACHER_PW),))
        db.commit()
    return app


def login(client, username, password):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def logged_in(app, username="boss", password=ADMIN_PW):
    client = app.test_client()
    res = login(client, username, password)
    assert res.status_code == 200
    return client, res.get_json()["csrf_token"]


def rows(app, sql):
    with app.app_context():
        return [dict(r) for r in get_db().execute(sql).fetchall()]


# --- login ---
def test_login_ok_sets_safe_cookie_and_csrf_token(app):
    res = login(app.test_client(), " BOSS ", ADMIN_PW)           # username is normalized
    assert res.status_code == 200
    data = res.get_json()
    assert data["user"]["role"] == "admin" and data["csrf_token"] and "password" not in str(data)
    cookie = res.headers.getlist("Set-Cookie")[0]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Secure" not in cookie


def test_cookie_is_secure_when_configured(app):
    app.config["SESSION_COOKIE_SECURE"] = True
    assert "Secure" in login(app.test_client(), "boss", ADMIN_PW).headers.getlist("Set-Cookie")[0]


def test_failures_look_identical_and_set_no_cookie(app):
    bodies = []
    for user, password in [("boss", "wrong password 123"), ("nobody", "whatever password"), ("gone", TEACHER_PW)]:
        res = login(app.test_client(), user, password)
        assert res.status_code == 401 and not res.headers.getlist("Set-Cookie")
        bodies.append(res.get_json())
    assert bodies[0] == bodies[1] == bodies[2]


def test_login_requires_json(app):
    assert app.test_client().post("/api/auth/login", data={"username": "boss", "password": ADMIN_PW}).status_code == 415


def test_overlong_password_rejected(app):
    assert login(app.test_client(), "boss", "x" * 500).status_code == 401


def test_rate_limit_blocks_even_correct_password(app):
    client = app.test_client()
    for _ in range(5):
        assert login(client, "boss", "wrong password 123").status_code == 401
    res = login(client, "boss", ADMIN_PW)
    assert res.status_code == 429 and int(res.headers["Retry-After"]) > 0
    assert login(client, "teach", TEACHER_PW).status_code == 200      # other usernames are not affected


# --- sessions ---
def test_health_is_public_but_everything_else_needs_a_session(app):
    client = app.test_client()
    assert client.get("/api/health").status_code == 200
    for path in ("/api/auth/me", "/api/users"):
        assert client.get(path).status_code == 401


def test_me_returns_user_without_secrets(app):
    client, _ = logged_in(app)
    data = client.get("/api/auth/me").get_json()
    assert data["user"]["username"] == "boss" and "password_hash" not in str(data)


def test_bad_cookie_is_rejected(app):
    client = app.test_client()
    client.set_cookie("attendance_sid", "not-a-real-token")
    assert client.get("/api/auth/me").status_code == 401


def test_session_token_is_not_stored_in_plaintext(app):
    client, _ = logged_in(app)
    token = client.get_cookie("attendance_sid").value
    stored = rows(app, "SELECT id FROM sessions")
    assert len(stored) == 1 and stored[0]["id"] != token and token not in str(stored)


def test_logout_destroys_session(app):
    client, csrf = logged_in(app)
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
    assert rows(app, "SELECT id FROM sessions") == []
    assert client.get("/api/auth/me").status_code == 401


def test_expired_and_idle_sessions_are_rejected(app):
    client, _ = logged_in(app)
    with app.app_context():
        get_db().execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00Z'")
        get_db().commit()
    assert client.get("/api/auth/me").status_code == 401
    client, _ = logged_in(app)
    with app.app_context():
        get_db().execute("UPDATE sessions SET last_seen_at = '2000-01-01T00:00:00Z'")
        get_db().commit()
    assert client.get("/api/auth/me").status_code == 401


def test_deactivated_user_loses_existing_session(app):
    client, _ = logged_in(app, "teach", TEACHER_PW)
    with app.app_context():
        get_db().execute("UPDATE users SET is_active = 0 WHERE username = 'teach'")
        get_db().commit()
    assert client.get("/api/auth/me").status_code == 401


# --- CSRF ---
def test_state_changing_request_needs_csrf_token(app):
    client, csrf = logged_in(app)
    body = {"username": "newteach", "password": "new teacher pass 1", "role": "teacher"}
    assert client.post("/api/users", json=body).status_code == 403
    assert client.post("/api/users", json=body, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    assert client.post("/api/users", json=body, headers={"X-CSRF-Token": csrf}).status_code == 201


# --- roles (allowed and forbidden) ---
def test_admin_can_list_and_create_users_without_hashes_leaking(app):
    client, csrf = logged_in(app)
    listed = client.get("/api/users")
    assert listed.status_code == 200 and "password" not in str(listed.get_json())
    res = client.post("/api/users", headers={"X-CSRF-Token": csrf},
                      json={"username": "NewTeach", "password": "new teacher pass 1", "role": "teacher"})
    assert res.status_code == 201 and res.get_json()["user"]["username"] == "newteach"
    assert "password" not in str(res.get_json())
    assert login(app.test_client(), "newteach", "new teacher pass 1").status_code == 200


def test_teacher_is_forbidden_on_admin_endpoints(app):
    client, csrf = logged_in(app, "teach", TEACHER_PW)
    assert client.get("/api/users").status_code == 403
    res = client.post("/api/users", headers={"X-CSRF-Token": csrf},
                      json={"username": "sneaky", "password": "sneaky password 1", "role": "admin"})
    assert res.status_code == 403
    assert rows(app, "SELECT id FROM users WHERE username = 'sneaky'") == []


def test_create_user_validation_and_duplicates(app):
    client, csrf = logged_in(app)
    h = {"X-CSRF-Token": csrf}
    assert client.post("/api/users", headers=h, json={"username": "x", "password": "new teacher pass 1", "role": "teacher"}).status_code == 400
    assert client.post("/api/users", headers=h, json={"username": "okname", "password": "short", "role": "teacher"}).status_code == 400
    assert client.post("/api/users", headers=h, json={"username": "okname", "password": "new teacher pass 1", "role": "root"}).status_code == 400
    assert client.post("/api/users", headers=h, json={"username": "TEACH", "password": "new teacher pass 1", "role": "teacher"}).status_code == 409


# --- audit ---
def test_audit_records_logins_without_secrets(app):
    login(app.test_client(), "boss", "wrong password 123")
    login(app.test_client(), "boss", ADMIN_PW)
    events = rows(app, "SELECT * FROM audit_events WHERE action = 'auth.login' ORDER BY id")
    assert [e["outcome"] for e in events] == ["failure", "success"]
    assert all(e["request_id"] for e in events)
    dump = str(events)
    assert ADMIN_PW not in dump and "wrong password" not in dump