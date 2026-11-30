"""
created 2020-04-07
fleshing out the FullText object details
"""

"""
updated 2020-02-07 to follow the model I created
then again 2020-04-07 :-D

Create FullText object
    identify paragraph sections (new line or sentence max)
      store as a list of integer tuples, where the integers correspond to the index of the words that start and end the section, with exclusive upper bound.
        e.g. the first paragraph is identified as [0, 100) and contains 100 words; the second paragraph as [100,200), which  begins with the 101st word in the text
    Tokenize sentence sections
    Tokenize words by sentence
      store as list of integers (as above)

Summarize/Highlight
    (words are compared as stemmed and lowercase, original text is not modified)
    for each section selected for highlighting, store the range as integer tuple with exclusive upper bound: [0:12)
    Store in tables
        FullText
        Paragraph_Delims
        Sentence_Delims
        Highlight_Delims
after insert into database, get textID and store in FullText object

"""
import logging

log = logging.getLogger(__name__)

from marca.db import get_db
from marca.nlp import summarizer as summr
from marca.nlp import tokenize as tokenizer
from marca.nlp.delims import (
    getDelims_Paragraph,
    getDelims_Sentence,
    getDelims_Words,
    getParagraphList,
)


# full text reference (tokenized)
class FullText(dict):
    """inputText must be a list of tokenized words from the original text,
    with the original formatting and punctuation

    """

    def __init__(
        self,
        inputText="",
        title="Untitled",
        FullText_ID=None,
        owner=None,
        paragraphList=None,
        paragraphDelims=None,
        sentenceDelims=None,
        wordDelims=None,
        highlightDelims=None,
    ):
        self.text = inputText
        self.title = title
        self.db_ID = FullText_ID
        self.owner = owner
        if paragraphList is not None:
            self.paragraphList = paragraphList
        elif paragraphDelims is not None:
            # rebuild from stored delims; re-running TextTiling is very slow
            self.paragraphList = [inputText[pSlice] for pSlice in paragraphDelims]
        else:
            self.paragraphList = getParagraphList(inputText)
        # store as a list of integer tuples, where the integers correspond to the index of the words that start and end the section, with exclusive upper bound.
        # e.g. the first paragraph is identified as [0, 100) and contains 100 words; the second paragraph as [100,200), which  begins with the 101st word in the text
        # if FullText_ID is None:
        self.paragraphDelims = (
            paragraphDelims
            if paragraphDelims is not None
            else getDelims_Paragraph(self.paragraphList)
        )
        # (currently, paragraph tokens start at the beginning of new lines, and sentences append whitepace to the end of tokens)
        # Tokenize sentence sections
        self.sentenceDelims = (
            sentenceDelims
            if sentenceDelims is not None
            else getDelims_Sentence(inputText)
        )
        # Tokenize words by sentence
        # store as list of integers (as above)
        self.wordDelims = (
            wordDelims if wordDelims is not None else getDelims_Words(inputText)
        )
        self.highlightDelims = (
            highlightDelims
            if highlightDelims is not None
            else self._getHightlightDelims()
        )
        # else:
        #'''TODO?'''
        # retrieve delims from DB
        # like this?
        # try:
        # self = FullText.getFullText_fromDB(FullText_ID)
        # except Exception as e:
        # print('uh oh: ',e)

        dict.__init__(
            self,
            inputText=self.text,
            title=self.title,
            db_ID=self.db_ID,
            owner=self.owner,
        )
        # paragraphList=self.paragraphList,
        # paragraphDelims=self.paragraphDelims,
        # sentenceDelims=self.sentenceDelims,
        # wordDelims=self.wordDelims,
        # highlightDelims=self.highlightDelims
        # )

    def getWordsDict(self):
        wordDelims, wordsDict = getDelims_Words(self.text, returnListAlso=True)
        return wordsDict

    def _getHightlightDelims(self):
        """2020-04-12 this will shorten the overall summary length"""
        threshold_factor = 0.75

        wordList = tokenizer.word_tokenize_withDelims(self.text, self.wordDelims)
        #: creating a dictionary for the word frequency table
        freq_table = summr.create_frequency_table(self.text, wordList=wordList)
        #: tokenizing the sentences
        sentences = tokenizer.sent_tokenize_withDelims(self.text, self.sentenceDelims)
        #: find weighted frequencies of sentences
        sentence_scores = summr.find_weighted_frequencies(sentences, freq_table)
        #: getting the threshold
        threshold = summr.getThresholdUsingSentenceWeights(sentence_scores)
        threshold = threshold / threshold_factor
        #: summarize and return the highlighted section delimeters
        highlightDelims = summr.assembleSummary_withDelims(
            sentences, self.sentenceDelims, sentence_scores, threshold
        )

        return highlightDelims

    def getSentences(self):
        return tokenizer.sent_tokenize_withDelims(self.text, self.sentenceDelims)

    def getTextFromParagraphStart(self, pDelimStart, returnSliceOnly=False):
        for pSlice in self.paragraphDelims:
            pStart = pSlice.start
            if pStart == pDelimStart:
                if returnSliceOnly:
                    return pSlice
                else:
                    return self.text[pSlice]

    @staticmethod
    def getFullText_fromDB(FullText_ID):
        db = get_db()
        cur = db.cursor()

        # create an obj
        # textobject = FullText('''Social media platforms, specifically Twitter, experience several evidences of misinformation and disinformation in the form of rumors, conspiracies, and works of fiction in the current scenario. These stories have created substantial social and political unrest in recent times, which makes it pertinent to address them through policy-level interventions. These platforms are even flooded with memes citing fake stories and crime statistics designed to feed rightist conspiracy theories. Studies also explore the impact of non-verified information on critical events, like the outcome of the 2016 U.S. Presidential election [7]. Another popular event surrounding the Parkland shooting generated a host of hoax and disinformation theories. Several families of the victims were falsely accused and had to face social ostracism. Some doctored tweets even raised questions surrounding racism that led to social unrest.
        # Academic literature also highlights several instances of misinformation propagation on Twitter in the form of rumors, digital vigilantes, and false flags, amongst which was a popular case of rumors that emerged from Twitter after the 2013 Boston Marathon Bombing [8, 9]. The results from these studies reported that about 29% of the most viral posts turned out to be rumors and misinformation propagated surrounding the crisis. There have been similar instances in the domain of healthcare, politics, and natural disasters. The outbreak of Ebola was another event that triggered a series of false information trails [10]. The findings reported that about 59% of the content was misinformation and amongst that, the most common discussions stated that Ebola could have been cured by the plant Ewedu or by blood transfusion.
        #''')

        # get things from DB
        query = """SELECT * FROM FullTextObject WHERE FullText_ID = %s"""
        cur.execute(query, (FullText_ID,))
        GET_FROM_DB = cur.fetchone()
        # flash(f'query is {query}')
        # flash(f'Got GET_FROM_DB: {GET_FROM_DB}')

        text = GET_FROM_DB["full_text"]
        title = GET_FROM_DB["title"]
        owner = GET_FROM_DB["userID"]
        paragraphDelims = stringToList(GET_FROM_DB["paragraph_delims"])
        sentenceDelims = stringToList(GET_FROM_DB["sentence_delims"])
        highlightDelims = stringToList(GET_FROM_DB["highlight_delims"])
        wordDelims = stringToList(GET_FROM_DB["word_delims"])

        textobject = FullText(
            inputText=text,
            title=title,
            FullText_ID=FullText_ID,
            owner=owner,
            paragraphList=None,
            paragraphDelims=paragraphDelims,
            sentenceDelims=sentenceDelims,
            highlightDelims=highlightDelims,
            wordDelims=wordDelims,
        )
        # return the obj
        return textobject

    def submitToDB(fulltextObj, userAccountsID):
        if fulltextObj.owner is None:
            fulltextObj.owner = userAccountsID
        fullText = fulltextObj.text
        db = get_db()
        cur = db.cursor()

        # submit text to DB (parameterized, so quotes etc. in the text are safe)
        query = """INSERT INTO `FullText` (title, full_text) VALUES (%s, %s);"""
        cur.execute(query, (fulltextObj.title, fullText))
        # ID of this insert (not "latest row", which races with concurrent uploads)
        fulltextObj.db_ID = cur.lastrowid
        db.commit()

        # insert statement for text/user association
        cur.execute(
            """INSERT INTO `user_FullText_assoc` (`userID`, `FullTextID`)
            VALUES (%s, %s);""",
            (userAccountsID, fulltextObj.db_ID),
        )
        db.commit()

        # put the object attributes (delimeters) in DB
        delimQuery = """INSERT INTO Delims
        (
            fulltext_ID,
            paragraph_delims,
            sentence_delims,
            highlight_delims,
            word_delims
        )
        VALUES (%s, %s, %s, %s, %s);"""
        try:
            cur.execute(
                delimQuery,
                (
                    fulltextObj.db_ID,
                    str(fulltextObj.paragraphDelims),
                    str(fulltextObj.sentenceDelims),
                    str(fulltextObj.highlightDelims),
                    str(fulltextObj.wordDelims),
                ),
            )
        except Exception as e:
            log.error(f"FullText.submitToDB failed to insert Delims: {e}")
            # print(f'''
            #!
            #!
            #! e = {e}
            #!
            #! size of wordDelims is {len(fulltextObj.wordDelims)}
            #! and here it is:
            # {fulltextObj.wordDelims}
            #''')
        db.commit()
        # if this is -1, something went wrong
        return fulltextObj.db_ID

    # def __str__(self):
    # textlen = len(self.text)
    # return f'''FullText object:\n
    # my ID: {self.db_ID}
    # Title:"{self.title}", with text of {textlen} characters
    # Belongs to user with ID={self.owner}
    #'''


def userOwnsText(userID, textID):
    """True if the document textID belongs to the user userID"""
    try:
        textID = int(textID)
    except (TypeError, ValueError):
        return False
    db = get_db()
    cur = db.cursor()
    cur.execute(
        """SELECT 1 FROM `user_FullText_assoc`
        WHERE userID = %s AND FullTextID = %s LIMIT 1""",
        (userID, textID),
    )
    return cur.fetchone() is not None


def stringToList(stringIn, replaceStr="), ", replaceWith=")|", splitOn="|"):
    listOut = []
    #: get rid of opening and closing brackets
    stringIn = stringIn[1:-1]
    #: listify the string
    # tempList = stringIn.replace('[','').replace(']','').replace(replaceStr,replaceWith).split("|")
    tempList = stringIn.replace(replaceStr, replaceWith).split(splitOn)
    #: evaluate each item in the list
    for thing in tempList:
        try:
            listOut.append(eval(thing))
        except SyntaxError:
            log.info(
                f"""SyntaxError in FullText.stringToList with tempList = {tempList}"""
            )
    return listOut


class Highlight(dict):
    """a highlight object has attributes that refer to its relation to a
    FullText object
    """

    def __init__(
        self,
        textobject,
        startChar=0,
        endChar=0,
        userRating=0,
        userNotes="",
        highlightDelimsIndex=0,
    ):
        self.textobject = textobject
        self.start, self.end = startChar, endChar
        self.delims = slice(self.start, self.end)
        self.text = self.__getText()
        self.userRating = userRating
        self.userNotes = userNotes
        self.id = self.start
        self.paragraphParent = self.__getParagraphParent()

        dict.__init__(
            self,
            textobject=self.textobject,
            startChar=self.start,
            endChar=self.end,
            userRating=self.userRating,
            userNotes=self.userNotes,
        )

    def __getText(self):
        return self.textobject.text[self.delims]

    def __getParagraphParent(self):
        """returns the start delim of the parent paragraph"""
        pDelims = self.textobject.paragraphDelims
        # pText = self.textobject.text
        parent = pDelims[0]
        for pSlice in pDelims:
            if pSlice.start <= self.start:
                parent = pSlice
            else:
                break

        # print(f'return parent.start  {parent.start}')
        return parent.start

    def saveNotes(self, newNotes):
        updateQuery = """UPDATE `text_highlights_assoc`
            SET `userNotes` = %s
            WHERE FullTextID = %s AND highlight_start = %s;"""
        db = get_db()
        cur = db.cursor()
        cur.execute(updateQuery, (newNotes, self.textobject.db_ID, self.id))
        db.commit()

    def saveRating(self, rating):
        """Store a rating from 1 to 4 (validated by the caller)."""
        newRating = int(rating)

        updateQuery = """UPDATE `text_highlights_assoc`
            SET `userRating` = %s
            WHERE FullTextID = %s AND highlight_start = %s;"""
        db = get_db()
        cur = db.cursor()
        cur.execute(updateQuery, (newRating, self.textobject.db_ID, self.id))
        db.commit()

    @staticmethod
    def getHighlightFromDB(textobject, highlight_start):
        selectQuery = """SELECT `text_highlights_assoc`.`text_highlights_ID`,
            `text_highlights_assoc`.`FullTextID`,
            `text_highlights_assoc`.`highlight_start`,
            `text_highlights_assoc`.`highlight_end`,
            `text_highlights_assoc`.`userRating`,
            `text_highlights_assoc`.`userNotes`
            FROM `text_highlights_assoc`
            WHERE FullTextID = %s
            AND highlight_start = %s;
            """
        db = get_db()
        cur = db.cursor()
        cur.execute(selectQuery, (textobject.db_ID, highlight_start))
        result = cur.fetchone()
        if result is None:
            return None

        # userRating is stored as VARCHAR; normalize to an int (0 = unrated)
        try:
            userRating = int(result["userRating"])
        except (TypeError, ValueError):
            userRating = 0

        highlight = Highlight(
            textobject=textobject,
            startChar=result["highlight_start"],
            endChar=result["highlight_end"],
            userRating=userRating,
            userNotes=result["userNotes"],
        )

        return highlight

    def submitHighlightToDB(self):
        insertQuery = """INSERT INTO `text_highlights_assoc`
            (
            `FullTextID`,
            `highlight_start`,
            `highlight_end`,
            `userRating`,
            `userNotes`)
            VALUES (%s, %s, %s, %s, %s);"""
        params = (
            self.textobject.db_ID,
            self.start,
            self.end,
            self.userRating,
            self.userNotes,
        )

        # if db not in g:
        db = get_db()
        # else:
        # db = g.db
        cur = db.cursor()

        # submit to DB
        cur.execute(insertQuery, params)
        db.commit()

    @staticmethod
    def submitAllHighlightsFromText_toDB(textobject, submitToDB=True):
        textDict = {}
        for delims in textobject.highlightDelims:
            hlight = Highlight(
                textobject, startChar=delims.start, endChar=delims.stop
            )  # hlight = Highlight(textobject, delims)
            # textList.append(hlight)
            textDict[delims.start] = hlight
            if submitToDB:
                hlight.submitHighlightToDB()
        return textDict
