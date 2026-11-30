import pytest
from flask import g, session


def test_register(client, auth, db):
    assert client.get("/auth/register").status_code == 200
    response = auth.register()
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")
    rows = db("SELECT * FROM userAccounts WHERE email = %s", ("alice@example.com",))
    assert len(rows) == 1
    assert rows[0]["password"] != "secret"  # stored hashed


def test_register_does_not_leak_user_row(client, auth):
    auth.register()
    page = client.get("/dashboard").data
    assert b"looked for user" not in page
    assert b"pbkdf2" not in page and b"scrypt" not in page


@pytest.mark.parametrize(
    ("username", "password", "message"),
    (
        ("", "x", b"Username is required."),
        ("bob", "", b"Password is required."),
    ),
)
def test_register_validate_input(auth, username, password, message):
    response = auth.register(username, password)
    assert message in response.data


def test_register_duplicate(auth):
    auth.register()
    auth.logout()
    response = auth.register()
    assert b"is already registered" in response.data


def test_login(client, auth):
    auth.register()
    auth.logout()
    response = auth.login()
    assert response.headers["Location"].endswith("/dashboard")
    with client:
        client.get("/")
        assert session["user_id"] is not None
        assert g.user["email"] == "alice@example.com"


@pytest.mark.parametrize(
    ("username", "password", "message"),
    (
        ("nobody@example.com", "secret", b"Incorrect username."),
        ("alice@example.com", "wrong", b"Incorrect password."),
    ),
)
def test_login_validate_input(auth, username, password, message):
    auth.register()
    auth.logout()
    response = auth.login(username, password)
    assert message in response.data


def test_username_with_quotes(auth):
    name = "o\"brien's@example.com"
    assert auth.register(name, "pw").status_code == 302
    auth.logout()
    assert auth.login(name, "pw").status_code == 302


def test_login_sql_injection_rejected(auth):
    auth.register()
    auth.logout()
    response = auth.login('x" OR "1"="1', "anything")
    assert response.status_code == 200
    assert b"Incorrect username." in response.data


def test_logout(client, auth):
    auth.register()
    with client:
        auth.logout()
        assert "user_id" not in session


@pytest.mark.parametrize("path", ("/dashboard", "/1/review"))
def test_login_required(client, path):
    response = client.get(path)
    assert response.headers["Location"].endswith("/auth/login")
