import os

from flask import Flask

from . import auth, db
from .api.health import bp as health_bp
from .courses.routes import courses_bp, sessions_bp
from .students.routes import students_bp


def create_app(test_config: dict | None = None) -> Flask:
    # App factory: tests mein bhi isi se naya app banega
    app = Flask(__name__)

    # DB file runtime data hai (git mein nahi jati): instance/ folder ya ATTENDANCE_DB se
    app.config["DATABASE"] = os.environ.get("ATTENDANCE_DB") or os.path.join(app.instance_path, "attendance.db")
    if test_config:
        app.config.update(test_config)
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)

    db.init_app(app)
    auth.init_app(app)

    # Saare API routes /api ke neeche
    app.register_blueprint(health_bp, url_prefix="/api")
    for bp in (students_bp, courses_bp, sessions_bp):
        app.register_blueprint(bp, url_prefix="/api")
    return app