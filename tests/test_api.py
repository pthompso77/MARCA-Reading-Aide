"""JSON API used by the review page."""

import pytest


def _highlights(db, doc):
    return [
        r["highlight_start"]
        for r in db(
            "SELECT highlight_start FROM text_highlights_assoc WHERE FullTextID = %s "
            "ORDER BY highlight_start",
            (doc,),
        )
    ]


def _row(db, doc, start):
    return db(
        "SELECT userNotes, userRating FROM text_highlights_assoc "
        "WHERE FullTextID = %s AND highlight_start = %s",
        (doc, start),
    )[0]


@pytest.fixture
def doc(auth, upload):
    auth.register()
    return upload()


def test_requires_login(api):
    response = api("GET", "1/highlights/0")
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required."}


def test_get_highlight(api, db, doc):
    start = _highlights(db, doc)[0]
    response = api("GET", f"{doc}/highlights/{start}")
    assert response.status_code == 200
    data = response.get_json()
    assert data["highlight"]["start"] == start
    assert data["highlight"]["text"].strip()
    assert data["highlight"]["rating"] == 0 and data["highlight"]["notes"] == ""
    assert 'class="word"' in data["paragraph"]["html"]
    assert f'id="H{start}"' in data["paragraph"]["html"]


def test_unknown_highlight_404(api, doc):
    response = api("GET", f"{doc}/highlights/999999")
    assert response.status_code == 404
    assert response.get_json()["error"] == "Highlight not found."


def test_save_notes_and_rating(api, db, doc):
    start = _highlights(db, doc)[0]
    notes = 'It\'s "great"\n50% done_ok @me <b>'
    assert (
        api("PUT", f"{doc}/highlights/{start}/notes", {"notes": notes}).status_code
        == 200
    )
    assert (
        api("PUT", f"{doc}/highlights/{start}/rating", {"rating": 3}).status_code == 200
    )

    row = _row(db, doc, start)
    assert row["userNotes"] == notes
    assert int(row["userRating"]) == 3

    highlight = api("GET", f"{doc}/highlights/{start}").get_json()["highlight"]
    assert highlight["notes"] == notes
    assert highlight["rating"] == 3


@pytest.mark.parametrize(
    "body", ({"rating": 0}, {"rating": 5}, {"rating": "3"}, {"rating": True}, {}, None)
)
def test_bad_rating_rejected(api, db, doc, body):
    start = _highlights(db, doc)[0]
    response = api("PUT", f"{doc}/highlights/{start}/rating", body)
    assert response.status_code == 400
    assert int(_row(db, doc, start)["userRating"]) == 0


def test_bad_notes_rejected(api, db, doc):
    start = _highlights(db, doc)[0]
    assert (
        api("PUT", f"{doc}/highlights/{start}/notes", {"notes": 5}).status_code == 400
    )


def test_save_notes_unknown_highlight(api, doc):
    response = api("PUT", f"{doc}/highlights/999999/notes", {"notes": "x"})
    assert response.status_code == 404


def test_paragraphs_with_and_without_highlights(app, api, db, doc):
    from marca.models import FullText

    with app.test_request_context():
        textobject = FullText.getFullText_fromDB(doc)
    highlights = _highlights(db, doc)

    for p in textobject.paragraphDelims:
        response = api("GET", f"{doc}/paragraphs/{p.start}")
        assert response.status_code == 200
        data = response.get_json()
        assert data["paragraph"]["start"] == p.start
        inside = [h for h in highlights if p.start <= h < p.stop]
        if inside:
            assert data["highlight"]["start"] == min(inside)
        else:
            assert data["highlight"] is None


def test_unknown_paragraph_404(api, doc):
    assert api("GET", f"{doc}/paragraphs/123456").status_code == 404


def test_other_user_gets_404(auth, api, db, doc):
    start = _highlights(db, doc)[0]
    auth.logout()
    auth.register("mallory@example.com")

    assert api("GET", f"{doc}/highlights/{start}").status_code == 404
    assert api("GET", f"{doc}/paragraphs/0").status_code == 404
    assert (
        api("PUT", f"{doc}/highlights/{start}/notes", {"notes": "HACKED"}).status_code
        == 404
    )
    assert (
        api("PUT", f"{doc}/highlights/{start}/rating", {"rating": 1}).status_code == 404
    )
    row = _row(db, doc, start)
    assert row["userNotes"] != "HACKED" and int(row["userRating"]) == 0
