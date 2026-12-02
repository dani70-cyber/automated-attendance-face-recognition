"""Admin setup: one-time command with a hidden password prompt (no default credentials in source)."""
import click
from flask.cli import with_appcontext

from ..db import get_db, init_db
from .passwords import hash_password, normalize_username, validate_password, validate_username


@click.command("create-admin")
@click.option("--username", prompt=True, help="Admin username (3-32 chars: a-z 0-9 . _ -)")
@click.password_option(confirmation_prompt=True)
@with_appcontext
def create_admin_command(username: str, password: str) -> None:
    username = normalize_username(username)
    problem = validate_username(username) or validate_password(password)
    if problem:
        raise click.ClickException(problem)

    init_db()                                           # safe to repeat, so setup is one step
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
        raise click.ClickException("that username already exists")

    cur = db.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'admin')",
                     (username, hash_password(password)))
    db.execute("INSERT INTO audit_events (actor_user_id, action, resource_type, resource_id, outcome, metadata) "
               "VALUES (NULL, 'user.create', 'user', ?, 'success', 'role=admin via setup command')",
               (str(cur.lastrowid),))
    db.commit()
    click.echo(f"admin '{username}' created")