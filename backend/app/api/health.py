from flask import Blueprint, jsonify

# Health blueprint: sirf check karta hai ke server zinda hai
bp = Blueprint("health", __name__)


@bp.get("/health")
def health():
    return jsonify(status="ok", service="attendance-api")
