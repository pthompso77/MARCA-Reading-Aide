"""
Main page for Marca app (index)
"""

import html
import logging

log = logging.getLogger(__name__)

from marca.models import FullText, Highlight, userOwnsText

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.exceptions import abort

from marca.auth import login_required
from marca.db import get_db
from marca.nlp.summarizer import doArticleSummary


#: Initialize Blueprint
bp = Blueprint("marcaBP", __name__)

"""=======================Variables======================="""

# HTTP request methods
GET = "GET"
POST = "POST"
# HTTP codes
http_notFound = 404
http_forbidden = 403


@bp.route("/dev/db", methods=(GET, POST))
@login_required
def devDB():

    # runs arbitrary SQL: only available when the app runs in debug mode
    if not current_app.debug:
        abort(http_notFound)

    db = get_db()
    cur = db.cursor()

    if request.method == POST:
        query = request.form["query"]
        # query = db.escape(query)
        DBexec = cur.execute(query)
        db.commit()
        DBresult = cur.fetchall()

        return render_template(
            "dev/db.html", query=query, DBexec=DBexec, DBresult=DBresult
        )

    return render_template("dev/db.html")


"""=============================INDEX VIEW============================="""

# Database table names
fullTextTable = "FullText"
userTable = "userAccounts"


@bp.route("/")
def index():
    return render_template("summary/index.html")


"""=============================DASHBOARD VIEW============================="""


@bp.route("/dashboard", methods=(GET, POST))
@login_required
def dashboard():
    # TODO
    #: get userAccountsID from g.user
    try:
        userAccountsID = g.user["userID"]
    except Exception as e:
        return f"""Nope: {e}"""

    """ (as a logged-in user)
        Submit a new text document that will be uploaded to DB and available
        to review and interact with.

    request form name = newFullText
    """
    # if method is POST
    if request.method == POST:
        # Get the text form submitted
        fullText = request.form["newFullText"]
        title = request.form["textTitle"]
        if title == "":
            title = "Untitled"
        textobject = FullText(fullText, title=title)
        FullText.submitToDB(textobject, userAccountsID)

        # now submit all the highlighted sections too
        Highlight.submitAllHighlightsFromText_toDB(textobject)

        flash("Document Uploaded Successfully")
    # continues if POST, jumps here if GET
    #: select texts from DB that match user
    userTexts = getTextAssociatedWithUserID(userAccountsID)

    #: render the dashboard template, send the user Texts also
    return render_template("summary/dashboard.html", userTexts=userTexts)


@bp.route("/<int:textID>/delete", methods=(POST,))
@login_required
def deleteText(textID):
    """Deletes one of the user's documents and its highlights, notes and ratings"""
    if not userOwnsText(g.user["userID"], textID):
        abort(http_notFound)
    db = get_db()
    cur = db.cursor()
    for table, column in (
        ("text_highlights_assoc", "FullTextID"),
        ("Delims", "fulltext_ID"),
        ("user_FullText_assoc", "FullTextID"),
        ("FullText", "FullText_ID"),
    ):
        cur.execute(f"DELETE FROM `{table}` WHERE `{column}` = %s", (textID,))
    db.commit()
    flash("Document deleted")
    return redirect(url_for("marcaBP.dashboard"))


"""===========Dashboard helpers==========="""


def getTextAssociatedWithUserID(userAccountsID):
    db = get_db()
    cur = db.cursor()

    query = """SELECT u.email, ft.FullText_ID, ft.title, ft.text_tokenized,
    ft.full_text FROM userAccounts u, `FullText` ft
    INNER JOIN user_FullText_assoc fta
    ON ft.FullText_ID = fta.FullTextID
    WHERE fta.userID = %s AND fta.userID = u.userID;
    """
    cur.execute(query, (userAccountsID,))
    response = cur.fetchall()
    return response


"""============================== REVIEW VIEW============================="""


@bp.route("/<int:textID>/review", methods=(GET,))
@login_required
def review(textID):
    if textID == 0:  # then i'm testing
        return render_template("summary/review.html", textID=textID)

    """ Displays selected text for review:
    - Retrieves a FullText object from the database
    - sends the text object to the review template to fill:
        + First paragraph
            - with highlights highlighted
        + all other highlights in Navigation panel
            - with paragraph separators
        + First Highlight selected:
            - active-highlight span filled
            - notes filled (from DB)
            - rating filled (from DB)
    """

    if not userOwnsText(g.user["userID"], textID):
        abort(http_notFound)

    # - Retrieve a FullText object from the database
    textobject = FullText.getFullText_fromDB(textID)
    # - send the text object to the review template to fill:
    # + First paragraph
    # - with highlights highlighted
    # + all other highlights in Navigation panel
    highlightedSections = getHighlightedSections(
        textobject
    )  # dictionary of {index:Highlight}

    # flash('indexing:'+str(highlightedSections[428]))
    # flash(f'<a id="{highlight.id}" href="#{highlight.paragraphParent}" class="nav-links pseudolink"> {highlight.text} </a>')
    currentParagraph = prepareParagraphForDisplay(textobject, paragraphIndex=0)
    # - with paragraph separators
    # + First Highlight selected:
    # - active-highlight span filled
    # - notes filled (from DB)
    # - rating filled (from DB)

    # TODO finish this

    # TODO: get more than just the text from DB, etc... (make a FullText object?)

    g.user["Highlights"] = highlightedSections
    try:
        g.user["activeHighlight"] = next(iter(highlightedSections.values()))
    except StopIteration as s:
        log.info(f"""documents.review() excepted StopIteration: {s}""")
        g.user["activeHighlight"] = ""

    return render_template(
        "summary/review.html",
        textID=textID,
        text=textobject.text,
        textobject=textobject,
        highlights=highlightedSections,
        currentParagraph=currentParagraph,
    )
    # (or return a redirect?)


"""===========Review helpers==========="""


def prepareParagraphForDisplay(textobject, paragraphIndex=0, paragraphStartDelim=None):
    """adds span around highlighted sections"""
    if paragraphStartDelim is None:
        paragraphDelims = textobject.paragraphDelims[paragraphIndex]
    else:
        paragraphDelims = textobject.getTextFromParagraphStart(
            paragraphStartDelim, returnSliceOnly=True
        )
    paragraphForDisplay = ""
    wordsDict = textobject.getWordsDict()
    start = paragraphDelims.start
    stop = paragraphDelims.stop

    for index, word in wordsDict.items():
        # if index < start or index > stop:
        # if index < stop and index > start:
        if index > stop:
            break
        if index >= start:
            # escape the user's text: this markup is rendered unescaped
            newWord = f'<span id="{str(index)}" class="word">{html.escape(word)}</span>'
            wordsDict[index] = newWord

    hDelims = textobject.highlightDelims
    previousPointer = -1
    for delim in hDelims:
        # if delim.start < start or delim.start > stop:
        #    break
        if delim.start < start:
            continue
        if delim.start >= stop:
            break
        """start delete?"""
        delim_start = "..."
        try:
            delim_start = wordsDict[delim.start]
        except:
            pass
        startWord = f"""&nbsp;<span id="H{delim.start}"class=highlighted onclick="refresh_active_highlight(this)">
        {delim_start}"""
        wordsDict[delim.start] = startWord
        if previousPointer >= 0:
            closeSpanAt(wordsDict, previousPointer)
        # wordsDict[delim.stop] =  '</span>' + wordsDict[delim.stop]
        previousPointer = delim.stop
        # print(f'''
        # wordsDict[delim.stop] is {wordsDict[delim.stop]} where stop is {delim.stop}
        #''')
        # flash(wordsDict[delim.start])
        # flash(wordsDict[delim.stop])
    # finish up
    if previousPointer >= 0:
        closeSpanAt(wordsDict, previousPointer)

    for index, word in wordsDict.items():
        if index < start:
            continue
        if index > stop:
            break
        paragraphForDisplay += word

    return paragraphForDisplay  # + '<br>'+str(textobject.highlightDelims)


def closeSpanAt(wordsDict, pointer):
    """closes a highlight span at character index `pointer`.
    If a word starts there, the closing tag goes before it; otherwise
    (e.g. a highlight ending at the end of the text) it is appended to the
    last word before `pointer`."""
    if pointer in wordsDict:
        wordsDict[pointer] = "</span>" + wordsDict[pointer]
        return
    earlier = [index for index in wordsDict if index < pointer]
    if earlier:
        lastIndex = max(earlier)
        wordsDict[lastIndex] = wordsDict[lastIndex] + "</span>"


def getHighlightedSections(textobject):
    return Highlight.submitAllHighlightsFromText_toDB(textobject, submitToDB=False)
    """returns a dictionary of Highlight objects"""
    # textList = []
    textDict = {}
    for delims in textobject.highlightDelims:
        hlight = Highlight(
            textobject, startChar=delims.start, endChar=delims.stop
        )  # hlight = Highlight(textobject, delims)
        # textList.append(hlight)
        textDict[delims.start] = hlight
        # flash(f'got highlight:{delims.start}, {hlight}')
    return textDict


"""=======================Actions======================="""


@bp.route("/submitText", methods=(POST, GET))
def submitText():
    """takes submitted text
    returns a summary
    name = userInput
    """
    originalText = "hey"
    originalText = request.form["userInput"]

    # OLD

    summary = "shorter..."
    summary, freq_table, sentences, sentence_scores, threshold = doArticleSummary(
        originalText, threshold_factor=0.75, test_mode=True, summary_as_list=True
    )

    percentOfOriginal = 100 * (len(summary) / len(sentence_scores))
    percentOfOriginal = f"""{percentOfOriginal:.0f}"""

    return render_template(
        "summary/homepage_summary.html",
        summary=summary,
        percentOfOriginal=percentOfOriginal,
    )
    # return render_template('dev/db.html', summary=summary, \
    # sentences=fullText.getSentences(), \
    # sentence_scores=sentence_scores, ft = freq_table)
