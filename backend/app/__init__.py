from flask import Flask

from .api.health import bp as health_bp


def create_app() -> Flask:
    # App factory: tests mein bhi isi se naya app banega
    app = Flask(__name__)

    # Saare API routes /api ke neeche
    app.register_blueprint(health_bp, url_prefix="/api")
    return app
