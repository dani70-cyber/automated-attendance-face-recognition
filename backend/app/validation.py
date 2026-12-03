"""Small input checks shared by the API routes (docs/design/05, section 4)."""
import re
from datetime import datetime

from flask import request

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def json_body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def clean_text(value, max_len: int):
    """Trimmed non-empty string up to max_len, else None."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if 0 < len(value) <= max_len else None


def parse_date(value):
    """'YYYY-MM-DD' -> date, else None."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_utc_ts(value):
    """'YYYY-MM-DDTHH:MM:SSZ' -> datetime, else None."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None