"""
Test fixtures.

Tests run against a separate MySQL database (TEST_DB, created if needed) on the
same server as the app, so the real data is never touched. Start MySQL with
`docker compose up -d db`, then run `uv run pytest`.
"""

import pymysql
import pytest

from marca import create_app
from marca.db import connect, get_db, migrate

TEST_DB = "marca_test"
TABLES = (
    "text_highlights_assoc",
    "Delims",
    "user_FullText_assoc",
    "FullText",
    "userAccounts",
)


def _make_app(**overrides):
    config = {
        "TESTING": True,
        "CSRF_ENABLED": False,
        "DB_NAME": TEST_DB,
    }
    config.update(overrides)
    return create_app(config)


@pytest.fixture(scope="session")
def _test_database():
    """Create the test database and apply migrations once per test run."""
    app = _make_app()
    conn = pymysql.connect(
        host=app.config["DB_HOST"],
        port=app.config["DB_PORT"],
        user=app.config["DB_USER"],
        password=app.config["DB_PASSWORD"],
    )
    with conn.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{TEST_DB}`")
    conn.close()
    migrate(app.config)


@pytest.fixture
def app(_test_database):
    app = _make_app()
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            for table in TABLES:
                cur.execute(f"TRUNCATE TABLE `{table}`")
        conn.commit()
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def runner(app):
    return app.test_cli_runner()


@pytest.fixture
def db(app):
    """Run a query against the test database: db(sql, params) -> list of dict rows."""

    def run(sql, params=()):
        conn = connect(app.config)
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        conn.commit()
        conn.close()
        return list(rows)

    return run


class AuthActions:
    def __init__(self, client):
        self._client = client

    def register(self, username="alice@example.com", password="secret"):
        return self._client.post(
            "/auth/register", data={"username": username, "password": password}
        )

    def login(self, username="alice@example.com", password="secret"):
        return self._client.post(
            "/auth/login", data={"username": username, "password": password}
        )

    def logout(self):
        return self._client.get("/auth/logout")


@pytest.fixture
def auth(client):
    return AuthActions(client)


SAMPLE_TEXT = (
    "Social media platforms spread information quickly. Misinformation spreads "
    "on social media platforms even faster than accurate information. Studies of "
    "social media misinformation show that rumors gain traction during crises. "
    "Users rarely verify the source of the information they share.\n\n"
    "Platforms have tried labeling misinformation. The weather was pleasant on "
    "Tuesday. Researchers continue to study how misinformation spreads on social "
    "media platforms and how to slow it down.\n"
)


@pytest.fixture
def upload(client, db):
    """Upload a document as the logged-in user; returns its FullText_ID."""

    def do_upload(text=SAMPLE_TEXT, title="Sample"):
        response = client.post(
            "/dashboard", data={"textTitle": title, "newFullText": text}
        )
        assert response.status_code == 200
        rows = db(
            "SELECT FullText_ID FROM `FullText` WHERE title = %s "
            "ORDER BY FullText_ID DESC LIMIT 1",
            (title,),
        )
        return rows[0]["FullText_ID"]

    return do_upload


@pytest.fixture
def api(client):
    """Call the review-page JSON API: api(method, path, json=None) -> response.
    `path` is relative to /api/documents/."""

    def call(method, path, json=None, headers=None):
        return client.open(
            "/api/documents/" + path, method=method, json=json, headers=headers or {}
        )

    return call
