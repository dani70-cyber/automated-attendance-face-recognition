"""SQLite access: one connection per request, foreign keys always on."""
import sqlite3
from pathlib import Path

import click
from flask import current_app, g

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")   # off by default in SQLite, needed on every connection
        g.db = conn
    return g.db


def close_db(_exc=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db() -> None:
    """Create tables if missing. Not a migration tool: schema changes need a new step."""
    get_db().executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


@click.command("init-db")
def init_db_command() -> None:
    init_db()
    click.echo("database ready")


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)