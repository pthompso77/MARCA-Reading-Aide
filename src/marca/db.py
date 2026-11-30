"""Database access (one PyMySQL connection per request) and schema migrations.

Migrations are plain SQL files in marca/migrations/, applied in filename order
with yoyo-migrations, which records what has run in the database:

    flask --app marca db upgrade    # apply pending migrations
    flask --app marca db status     # list migrations and whether they are applied

To change the schema, add the next numbered file (e.g. 0002_add_index.sql),
optionally with a matching 0002_add_index.rollback.sql.
"""

from contextlib import contextmanager
from importlib import resources
from urllib.parse import quote

import click
import pymysql
from flask import current_app, g
from flask.cli import AppGroup
from pymysql.cursors import DictCursor
from yoyo import get_backend, read_migrations


def connect(config):
    """Open a new connection using the app's DB_* settings."""
    return pymysql.connect(
        host=config["DB_HOST"],
        port=config["DB_PORT"],
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        database=config["DB_NAME"],
        charset="utf8mb4",
        cursorclass=DictCursor,  # rows are dicts keyed by column name
    )


def get_db():
    """The connection for the current request, opened on first use and
    closed when the request (app context) ends."""
    if "db" not in g:
        g.db = connect(current_app.config)
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---- migrations ----


def _database_uri(config):
    user = quote(config["DB_USER"], safe="")
    password = quote(config["DB_PASSWORD"], safe="")
    host, port, name = config["DB_HOST"], config["DB_PORT"], config["DB_NAME"]
    return f"mysql://{user}:{password}@{host}:{port}/{name}"


@contextmanager
def _migration_backend(config):
    backend = get_backend(_database_uri(config))
    try:
        yield backend, read_migrations(str(resources.files("marca") / "migrations"))
    finally:
        backend.connection.close()


def migrate(config):
    """Apply pending migrations; returns the ids of those applied."""
    with _migration_backend(config) as (backend, migrations):
        with backend.lock():
            pending = backend.to_apply(migrations)
            backend.apply_migrations(pending)
    return [m.id for m in pending]


def migration_status(config):
    """[(migration id, applied?), ...] in order."""
    with _migration_backend(config) as (backend, migrations):
        return [(m.id, backend.is_applied(m)) for m in migrations]


db_cli = AppGroup("db", help="Database schema migrations.")


@db_cli.command("upgrade")
def upgrade_command():
    """Apply pending migrations."""
    applied = migrate(current_app.config)
    for migration_id in applied:
        click.echo(f"Applied {migration_id}")
    click.echo("Database is up to date")


@db_cli.command("status")
def status_command():
    """List migrations and whether each has been applied."""
    for migration_id, applied in migration_status(current_app.config):
        click.echo(f"{'applied' if applied else 'pending'}  {migration_id}")


def init_app(app):
    """Imported and called from the factory in __init__.py"""
    app.teardown_appcontext(close_db)
    app.cli.add_command(db_cli)
