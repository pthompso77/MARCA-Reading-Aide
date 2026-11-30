"""CSRF protection (disabled in the other tests for brevity)."""

import re

import pytest

from conftest import _make_app


@pytest.fixture
def csrf_client(_test_database):
    return _make_app(CSRF_ENABLED=True).test_client()


def _token(client, path):
    return (
        re.search(rb'name="csrf_token" value="([0-9a-f]+)"', client.get(path).data)
        .group(1)
        .decode()
    )


def test_post_without_token_rejected(csrf_client):
    response = csrf_client.post("/auth/login", data={"username": "a", "password": "b"})
    assert response.status_code == 400


def test_post_with_bad_token_rejected(csrf_client):
    csrf_client.get("/auth/login")
    response = csrf_client.post(
        "/auth/login", data={"username": "a", "password": "b", "csrf_token": "nope"}
    )
    assert response.status_code == 400


def test_form_token_accepted(csrf_client):
    token = _token(csrf_client, "/auth/register")
    response = csrf_client.post(
        "/auth/register",
        data={"username": "csrf@example.com", "password": "pw", "csrf_token": token},
    )
    assert response.status_code == 302


def test_ajax_header_token(csrf_client):
    token = _token(csrf_client, "/auth/register")
    csrf_client.post(
        "/auth/register",
        data={"username": "csrf2@example.com", "password": "pw", "csrf_token": token},
    )
    token = _token(csrf_client, "/dashboard")  # session changed on login
    url = "/api/documents/1/highlights/0/notes"
    assert csrf_client.put(url, json={"notes": "x"}).status_code == 400
    # with the header the request gets past the CSRF check (to a 404: no such doc)
    response = csrf_client.put(url, json={"notes": "x"}, headers={"X-CSRFToken": token})
    assert response.status_code == 404


def test_page_exposes_token_for_fetch(csrf_client):
    page = csrf_client.get("/").data
    assert b'<meta name="csrf-token" content="' in page


def test_get_not_checked(csrf_client):
    assert csrf_client.get("/").status_code == 200
