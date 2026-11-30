/* Review page behaviour. Talks to the JSON API in marca/api.py.
   review.html defines `apiBase` (/api/documents/<id>) and `paragraphStarts`. */

/* ---------- API ---------- */

function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : '';
}

/* fetch() wrapper: JSON in and out; rejects with the server's error message */
function apiRequest(method, path, body) {
    var options = {
        method: method,
        headers: {'Accept': 'application/json', 'X-CSRFToken': csrfToken()},
        credentials: 'same-origin',
    };
    if (body !== undefined) {
        options.headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(body);
    }
    return fetch(apiBase + path, options).then(function(response) {
        return response.json().catch(function() { return {}; }).then(function(data) {
            if (!response.ok) {
                throw new Error(data.error || ('Request failed (' + response.status + ')'));
            }
            return data;
        });
    });
}

/* ---------- state ---------- */

getHighlightID = function() {
    return $("#highlightID").val();
}

setHighlightID = function(highlightID) {
    $("#highlightID").val(highlightID);
}

var currentParagraphStart = null;
var viewRequestSeq = 0;   // only the latest paragraph/highlight request is rendered

/* ---------- rendering ---------- */

/* data: {paragraph: {start, html}, highlight: {start, text, rating, notes} | null} */
function renderView(data) {
    $('.active').removeClass('active');
    // paragraph HTML is built server-side from HTML-escaped words
    $("#paragraph-summary").html(data.paragraph.html);
    setCurrentParagraph(data.paragraph.start);
    $('input[name=userRating]').prop('checked', false);

    var h = data.highlight;
    if (h) {
        setHighlightID(h.start);
        $("#Nav" + h.start).addClass("active");
        $("#H" + h.start).addClass("active");
        $("#active-highlight").text(h.text);
        if (h.rating >= 1 && h.rating <= 4) {
            $('#rate' + h.rating).prop('checked', true);
        }
        $("#userNotes").val(h.notes);
    } else {
        setHighlightID('');
        $("#active-highlight").html("<em>No highlights in this paragraph.</em>");
        $("#userNotes").val('');
    }
}

function loadView(path) {
    flushNotesSave();
    var seq = ++viewRequestSeq;
    apiRequest('GET', path)
        .then(function(data) {
            if (seq === viewRequestSeq) {
                renderView(data);
            }
        })
        .catch(function(error) { showSaveStatus(error.message, true); });
}

/* ---------- highlights ---------- */

/* called with a nav link (id "Nav<start>") or a highlighted span (id "H<start>") */
refresh_active_highlight = function(obj) {
    if (!obj || !obj.id) {
        return;
    }
    var start = parseInt(obj.id.replace(/^(Nav|H)/, ''), 10);
    if (!isNaN(start)) {
        loadView('/highlights/' + start);
    }
}

/* ---------- rating and notes ---------- */

setRating = function(ratingValue) {
    var highlightID = getHighlightID();
    if (highlightID == "") {
        showSaveStatus('Select a highlight before rating', true);
        $('input[name=userRating]').prop('checked', false);
        return;
    }
    showSaveStatus('Saving…');
    apiRequest('PUT', '/highlights/' + highlightID + '/rating', {rating: parseInt(ratingValue, 10)})
        .then(function() { showSaveStatus('Rating saved'); })
        .catch(function(error) { showSaveStatus('Could not save rating: ' + error.message, true); });
}

saveNotes = function(quiet) {
    clearTimeout(notesSaveTimer);
    notesSaveTimer = null;
    var highlightID = getHighlightID();
    if (highlightID == "") {
        if (!quiet) {
            showSaveStatus('Select a highlight before adding notes', true);
        }
        return;
    }
    showSaveStatus('Saving…');
    apiRequest('PUT', '/highlights/' + highlightID + '/notes', {notes: $("#userNotes").val()})
        .then(function() { showSaveStatus('Notes saved'); })
        .catch(function(error) { showSaveStatus('Could not save notes: ' + error.message, true); });
}

/* autosave notes shortly after the user stops typing */
var notesSaveTimer = null;
scheduleNotesSave = function() {
    clearTimeout(notesSaveTimer);
    showSaveStatus('');
    notesSaveTimer = setTimeout(function() { saveNotes(true); }, 1500);
}

/* save pending notes now (before the active highlight changes) */
flushNotesSave = function() {
    if (notesSaveTimer !== null) {
        saveNotes(true);
    }
}

var saveStatusTimer = null;
showSaveStatus = function(message, isError) {
    clearTimeout(saveStatusTimer);
    $("#saveStatus").text(message).toggleClass("error", !!isError);
    if (message && !isError) {
        saveStatusTimer = setTimeout(function() { $("#saveStatus").text(''); }, 2500);
    }
}

/* ---------- paragraph navigation ---------- */

setCurrentParagraph = function(start) {
    currentParagraphStart = start;
    updateArrows();
}

currentParagraphIndex = function() {
    return paragraphStarts.indexOf(currentParagraphStart);
}

updateArrows = function() {
    var i = currentParagraphIndex();
    $("#left-arrow").toggleClass("disabled", i <= 0);
    $("#right-arrow").toggleClass("disabled", i < 0 || i >= paragraphStarts.length - 1);
}

showParagraphAt = function(index) {
    if (index < 0 || index >= paragraphStarts.length) {
        return; // already at the first/last paragraph
    }
    // move the position now, so quick repeated clicks keep advancing
    // instead of re-requesting the same paragraph while one is in flight
    setCurrentParagraph(paragraphStarts[index]);
    loadView('/paragraphs/' + paragraphStarts[index]);
}

navigateParagraph_previous = function() {
    showParagraphAt(currentParagraphIndex() - 1);
}

navigateParagraph_next = function() {
    showParagraphAt(currentParagraphIndex() + 1);
}

initializePage = function() {
    if (typeof paragraphStarts === "undefined" || paragraphStarts.length == 0) {
        return; // test page, or nothing to navigate
    }
    $("#left-arrow").on("click", navigateParagraph_previous);
    $("#right-arrow").on("click", navigateParagraph_next);
    // show the first paragraph (activating its first highlight, if any)
    setCurrentParagraph(paragraphStarts[0]);
    showParagraphAt(0);
}
