import sqlite3

from flask import Blueprint, current_app, g, jsonify, request

from .. import audit
from ..db import get_db
from . import passwords as pw
from .guards import role_required
from .sessions import COOKIE_NAME, absolute_seconds, create_session, destroy_session

auth_bp = Blueprint("auth", __name__)
users_bp = Blueprint("users", __name__)
_DUMMY_HASH = None


def _dummy_hash() -> str:                            # so unknown usernames cost the same time as wrong passwords
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = pw.hash_password("timing-equalizer-not-a-real-password")
    return _DUMMY_HASH


def _user_json(row) -> dict:
    return {"id": row["user_id"] if "user_id" in row.keys() else row["id"], "username": row["username"], "role": row["role"]}


@auth_bp.post("/auth/login")
def login():
    # JSON only: a cross-site form cannot send it, which blocks login CSRF
    if not request.is_json:
        return jsonify(error="JSON body required"), 415
    data = request.get_json(silent=True) or {}
    username = pw.normalize_username(str(data.get("username", "")))
    password = str(data.get("password", ""))
    limiter = current_app.extensions["login_limiter"]

    if limiter.blocked(username):
        audit.record("auth.login", "failure", metadata="rate_limited")
        resp = jsonify(error="too many attempts, try again later")
        resp.status_code = 429
        resp.headers["Retry-After"] = str(limiter.retry_after(username))
        return resp

    row = get_db().execute("SELECT id, username, role, is_active, password_hash FROM users WHERE username = ?",
                           (username,)).fetchone()
    too_long = len(password) > pw.MAX_PASSWORD_LEN
    verified = pw.verify_password("" if too_long else password, row["password_hash"] if row else _dummy_hash())
    if not (row and row["is_active"] and verified and not too_long):
        limiter.fail(username)
        audit.record("auth.login", "failure", actor_user_id=row["id"] if row else None)   # never log the typed username
        return jsonify(error="invalid credentials"), 401                                  # same answer for every failure

    limiter.clear(username)
    token, csrf = create_session(row["id"])
    audit.record("auth.login", "success", actor_user_id=row["id"], resource_type="user", resource_id=row["id"])
    resp = jsonify(user=_user_json(row), csrf_token=csrf)
    resp.set_cookie(COOKIE_NAME, token, httponly=True, samesite="Lax", path="/",
                    secure=bool(current_app.config.get("SESSION_COOKIE_SECURE")), max_age=absolute_seconds())
    return resp


@auth_bp.post("/auth/logout")
def logout():
    destroy_session(request.cookies.get(COOKIE_NAME, ""))
    audit.record("auth.logout", "success", actor_user_id=g.user["user_id"])
    resp = jsonify(ok=True)
    resp.delete_cookie(COOKIE_NAME, path="/")
    return resp


@auth_bp.get("/auth/me")
def me():
    return jsonify(user=_user_json(g.user), csrf_token=g.user["csrf_token"])


@users_bp.get("/users")
@role_required("admin")
def list_users():
    rows = get_db().execute("SELECT id, username, role, is_active, created_at FROM users ORDER BY id").fetchall()
    return jsonify(users=[dict(r) for r in rows])


@users_bp.post("/users")
@role_required("admin")
def create_user():
    data = request.get_json(silent=True) or {}
    username = pw.normalize_username(str(data.get("username", "")))
    password, role = str(data.get("password", "")), data.get("role")
    problem = pw.validate_username(username) or pw.validate_password(password) or (
        None if role in ("admin", "teacher") else "role must be admin or teacher")
    if problem:
        return jsonify(error=problem), 400
    try:
        cur = get_db().execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                               (username, pw.hash_password(password), role))
        get_db().commit()
    except sqlite3.IntegrityError:
        return jsonify(error="username already exists"), 409
    audit.record("user.create", "success", actor_user_id=g.user["user_id"], resource_type="user",
                 resource_id=cur.lastrowid, metadata=f"role={role}")
    return jsonify(user={"id": cur.lastrowid, "username": username, "role": role}), 201