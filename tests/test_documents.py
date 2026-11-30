"""Uploading, reviewing and deleting documents."""

from conftest import SAMPLE_TEXT


def test_upload_creates_rows(auth, upload, db):
    auth.register()
    doc = upload()
    assert (
        db("SELECT full_text FROM `FullText` WHERE FullText_ID = %s", (doc,))[0][
            "full_text"
        ]
        == SAMPLE_TEXT
    )
    assert (
        len(db("SELECT * FROM user_FullText_assoc WHERE FullTextID = %s", (doc,))) == 1
    )
    assert len(db("SELECT * FROM Delims WHERE fulltext_ID = %s", (doc,))) == 1
    assert (
        len(db("SELECT * FROM text_highlights_assoc WHERE FullTextID = %s", (doc,))) > 0
    )


def test_dashboard_lists_own_documents_only(client, auth, upload):
    auth.register("alice@example.com")
    upload(title="Alice doc")
    auth.logout()
    auth.register("bob@example.com")
    upload(title="Bob doc")
    page = client.get("/dashboard").data
    assert b"Bob doc" in page and b"Alice doc" not in page


def test_special_characters_stored_as_typed(auth, upload, db):
    auth.register()
    text = 'He said "hello" to me. It\'s 50% done_ok @home. A path C:\\temp is here.'
    doc = upload(text=text, title='Quotes "and" stuff')
    row = db("SELECT title, full_text FROM `FullText` WHERE FullText_ID = %s", (doc,))[
        0
    ]
    assert row["full_text"] == text
    assert row["title"] == 'Quotes "and" stuff'


def test_short_text_upload_and_review(client, auth, upload):
    auth.register()
    doc = upload(text="fdd", title="tiny")
    assert client.get(f"/{doc}/review").status_code == 200


def test_review(client, auth, upload):
    auth.register()
    doc = upload()
    response = client.get(f"/{doc}/review")
    assert response.status_code == 200
    assert b"var paragraphStarts = [0" in response.data
    assert b"class=highlighted" in response.data


def test_review_escapes_markup(client, auth, upload):
    auth.register()
    doc = upload(
        text="Tom & Jerry <script>alert(1)</script> ran. The <b>cat</b> sat down.",
        title="<i>markup</i>",
    )
    page = client.get(f"/{doc}/review").data
    assert (
        b"<script>alert" not in page
        and b"<b>cat" not in page
        and b"<i>markup" not in page
    )
    assert b"&lt;" in page and b"&amp;" in page


def test_review_other_users_document_404(client, auth, upload):
    auth.register("alice@example.com")
    doc = upload()
    auth.logout()
    auth.register("bob@example.com")
    assert client.get(f"/{doc}/review").status_code == 404


def test_review_missing_document_404(client, auth):
    auth.register()
    assert client.get("/9999/review").status_code == 404


def test_test_review_page(client, auth):
    auth.register()
    assert client.get("/0/review").status_code == 200


def test_delete(client, auth, upload, db):
    auth.register()
    doc = upload()
    response = client.post(f"/{doc}/delete")
    assert response.headers["Location"].endswith("/dashboard")
    for table, column in (
        ("FullText", "FullText_ID"),
        ("user_FullText_assoc", "FullTextID"),
        ("Delims", "fulltext_ID"),
        ("text_highlights_assoc", "FullTextID"),
    ):
        assert db(f"SELECT * FROM `{table}` WHERE `{column}` = %s", (doc,)) == []


def test_delete_requires_post(client, auth, upload):
    auth.register()
    doc = upload()
    assert client.get(f"/{doc}/delete").status_code == 405


def test_delete_other_users_document_404(client, auth, upload, db):
    auth.register("alice@example.com")
    doc = upload()
    auth.logout()
    auth.register("bob@example.com")
    assert client.post(f"/{doc}/delete").status_code == 404
    assert len(db("SELECT * FROM `FullText` WHERE FullText_ID = %s", (doc,))) == 1


def test_summarize(client):
    response = client.post("/submitText", data={"userInput": SAMPLE_TEXT})
    assert response.status_code == 200
    assert b"Summary (" in response.data
