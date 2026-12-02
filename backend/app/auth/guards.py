"""Deny by default: every /api endpoint needs a valid session unless it is listed as public.
State-changing requests also need the CSRF header. Role checks are done here, never in the frontend."""
import hmac
import uuid
from functools import wraps

from flask import g, jsonify, request

from .sessions import COOKIE_NAME, load_session

PUBLIC_ENDPOINTS = {"health.health", "auth.login"}
STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}


def guard():
    g.request_id = uuid.uuid4().hex
    g.user = None
    if not request.path.startswith("/api/") or request.endpoint in PUBLIC_ENDPOINTS:
        return None
    token = request.cookies.get(COOKIE_NAME)
    session = load_session(token) if token else None
    if session is None:
        return jsonify(error="authentication required"), 401
    g.user = session
    if request.method in STATE_CHANGING:
        sent = request.headers.get("X-CSRF-Token", "")
        if not hmac.compare_digest(sent.encode("utf-8"), session["csrf_token"].encode("utf-8")):
            return jsonify(error="invalid csrf token"), 403
    return None


def add_request_id(response):
    response.headers["X-Request-ID"] = g.get("request_id", "")
    return response


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.get("user") is None or g.user["role"] not in roles:
                return jsonify(error="forbidden"), 403
            return view(*args, **kwargs)
        return wrapped
    return decorator