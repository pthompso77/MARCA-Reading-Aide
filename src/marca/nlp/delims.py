"""Character offsets of words, sentences and paragraphs in a text.

Offsets are stored as slice objects with an exclusive upper bound, e.g. the
first paragraph of a text might be slice(0, 100). Pure NLTK; no Flask or DB.
"""


def getDelims_Words(inputText, returnListAlso=False):
    """
    Returns:
    a list of integer tuples, where the integers correspond to the index of
    the characters that start and end each word, with exclusive upper bound.
    [start, end)
    """
    from nltk.tokenize import TreebankWordTokenizer

    word_tokenizer = TreebankWordTokenizer()
    wordDelims = []
    wordsDict = {}
    previous_start = -1
    for this_start, this_end in word_tokenizer.span_tokenize(inputText):
        # delims = slice(previous_start, this_start)
        delims = slice(this_start, this_end)
        wordDelims.append(delims)
        word = inputText[previous_start:this_start]
        wordsDict[previous_start] = word  # wordsDict[this_start] = word
        previous_start = this_start

    #: add the last slice (ending at the end of the inputText)
    lastSlice = slice(previous_start, len(inputText))
    word = inputText[lastSlice]
    wordsDict[previous_start] = word
    #: remove the first slice [0:0]
    wordDelims.pop(0)
    wordsDict.pop(-1)

    if returnListAlso:
        return wordDelims, wordsDict
    return wordDelims


def getDelims_Sentence(inputText):
    """
    Returns:
    a list of integer tuples, where the integers correspond to the index of
    the words that start and end each sentence, with exclusive upper bound.
    [start, end)
    """
    from nltk.tokenize import PunktSentenceTokenizer

    sent_tokenizer = PunktSentenceTokenizer()
    sentenceDelims = []
    previous_start = 0
    for this_start, _this_end in sent_tokenizer.span_tokenize(inputText):
        delims = slice(previous_start, this_start)
        sentenceDelims.append(delims)
        previous_start = this_start

    #: add the last slice (ending at the end of the inputText)
    sentenceDelims.append(slice(previous_start, len(inputText)))
    #: remove the first slice [0:0]
    sentenceDelims.pop(0)
    return sentenceDelims


def getDelims_Paragraph(paragraphList, asDict=False):
    """
    Returns:
    a list of slices, where the integers correspond to the index of
    the words that start and end each paragraph, with exclusive upper bound.
    [start, end)
    """
    paragraphDelims = []
    paraDelimsDict = {}
    startDelim = 0
    for paragraph in paragraphList:
        paragraphLength = startDelim + len(paragraph)
        delims = slice(startDelim, paragraphLength)
        paragraphDelims.append(delims)
        paraDelimsDict[str(startDelim)] = delims
        startDelim = paragraphLength
    if asDict:
        return paraDelimsDict
    return paragraphDelims


def getParagraphList(inputText):
    from nltk.tokenize.texttiling import TextTilingTokenizer

    tiling_tokenizer = TextTilingTokenizer(demo_mode=False)
    try:
        paragraphList = tiling_tokenizer.tokenize(inputText)
    except ValueError:  # maybe the input was too short or didn't have a newline ending
        inputText += "\n\n"
        try:
            paragraphList = tiling_tokenizer.tokenize(inputText)
        except ValueError:  # still too short to segment: treat as one paragraph
            paragraphList = [inputText]

    return paragraphList
