"""Audit events (docs/design/05, section 8). Never pass passwords, cookies, keys, images or request bodies."""
from flask import g

from ..db import get_db


def record(action, outcome, actor_user_id=None, resource_type=None, resource_id=None, metadata=None) -> None:
    get_db().execute(
        "INSERT INTO audit_events (actor_user_id, action, resource_type, resource_id, request_id, outcome, metadata) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (actor_user_id, action, resource_type, None if resource_id is None else str(resource_id),
         g.get("request_id"), outcome, metadata))
    get_db().commit()