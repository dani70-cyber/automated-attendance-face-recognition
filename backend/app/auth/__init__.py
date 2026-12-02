from .commands import create_admin_command
from .guards import add_request_id, guard
from .ratelimit import LoginLimiter
from .routes import auth_bp, users_bp


def init_app(app) -> None:
    app.config.setdefault("SESSION_COOKIE_SECURE", False)      # set True when served over HTTPS
    app.extensions["login_limiter"] = LoginLimiter()
    app.before_request(guard)
    app.after_request(add_request_id)
    app.register_blueprint(auth_bp, url_prefix="/api")
    app.register_blueprint(users_bp, url_prefix="/api")
    app.cli.add_command(create_admin_command)