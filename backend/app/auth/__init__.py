from .commands import create_admin_command


def init_app(app) -> None:
    app.cli.add_command(create_admin_command)