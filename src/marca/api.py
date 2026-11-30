"""
JSON API used by the review page (replaces the old Sijax endpoint).

    GET  /api/documents/<id>/highlights/<start>          highlight + its paragraph
    GET  /api/documents/<id>/paragraphs/<start>          paragraph + its first highlight
    PUT  /api/documents/<id>/highlights/<start>/notes    {"notes": "..."}
    PUT  /api/documents/<id>/highlights/<start>/rating   {"rating": 1-4}

Views return {"paragraph": {"start", "html"}, "highlight": {...} | null}.
Paragraph HTML is built server-side from escaped words; everything else is
plain data that the client inserts as text.
"""

import logging

from flask import Blueprint, abort, g, jsonify, request
from werkzeug.exceptions import HTTPException

from marca.documents import prepareParagraphForDisplay
from marca.models import FullText, Highlight, userOwnsText

log = logging.getLogger(__name__)

bp = Blueprint("api", __name__, url_prefix="/api/documents/<int:doc_id>")


@bp.errorhandler(HTTPException)
def json_error(error):
    return jsonify(error=error.description), error.code


def _load_document(doc_id):
    if g.user is None:
        abort(401, "Login required.")
    if not userOwnsText(g.user["userID"], doc_id):
        abort(404, "Document not found.")
    return FullText.getFullText_fromDB(doc_id)


def _load_highlight(textobject, start):
    highlight = Highlight.getHighlightFromDB(textobject, start)
    if highlight is None:
        abort(404, "Highlight not found.")
    return highlight


def _view(textobject, paragraph_start, highlight):
    paragraph_html = prepareParagraphForDisplay(
        textobject, paragraphStartDelim=paragraph_start
    )
    return {
        "paragraph": {"start": paragraph_start, "html": paragraph_html},
        "highlight": (
            None
            if highlight is None
            else {
                "start": highlight.start,
                "text": highlight.text,
                "rating": highlight.userRating,
                "notes": highlight.userNotes or "",
            }
        ),
    }


@bp.get("/highlights/<int:start>")
def get_highlight(doc_id, start):
    textobject = _load_document(doc_id)
    highlight = _load_highlight(textobject, start)
    return _view(textobject, highlight.paragraphParent, highlight)


@bp.get("/paragraphs/<int:start>")
def get_paragraph(doc_id, start):
    """The paragraph starting at `start`, with its first highlight (if any)."""
    textobject = _load_document(doc_id)
    pSlice = textobject.getTextFromParagraphStart(start, returnSliceOnly=True)
    if pSlice is None:
        abort(404, "Paragraph not found.")
    starts = [
        h.start
        for h in textobject.highlightDelims
        if pSlice.start <= h.start < pSlice.stop
    ]
    highlight = _load_highlight(textobject, min(starts)) if starts else None
    return _view(textobject, start, highlight)


def _json_field(name, expected_type):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get(name), expected_type):
        abort(400, f"Expected JSON with a {name!r} field.")
    return data[name]


@bp.put("/highlights/<int:start>/notes")
def put_notes(doc_id, start):
    notes = _json_field("notes", str)
    highlight = _load_highlight(_load_document(doc_id), start)
    highlight.saveNotes(notes)
    return {"saved": "notes"}


@bp.put("/highlights/<int:start>/rating")
def put_rating(doc_id, start):
    rating = _json_field("rating", int)
    if isinstance(rating, bool) or not 1 <= rating <= 4:
        abort(400, "Rating must be an integer from 1 to 4.")
    highlight = _load_highlight(_load_document(doc_id), start)
    highlight.saveRating(rating)
    return {"saved": "rating"}
