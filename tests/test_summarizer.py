"""Word normalization and sentence scoring in the extractive summarizer."""

from marca.nlp.summarizer import (
    create_frequency_table,
    find_weighted_frequencies,
    normalize_terms,
)


def test_normalize_terms_stems_and_filters():
    assert normalize_terms(["Rumors", "rumor", "rumors.", "“Rumors”"]) == ["rumor"] * 4
    assert normalize_terms(["Studies", "studying"]) == ["studi", "studi"]
    # stopwords (any case) and pure punctuation are dropped
    assert normalize_terms(["The", "and", ",", ".", "--", "It's"]) == []


def test_frequency_table_groups_word_forms():
    table = create_frequency_table(
        "", wordList=["Rumor", "rumors", "RUMORS.", "spread", "the", ","]
    )
    assert table == {"rumor": 3, "spread": 1}


def test_sentence_weights_use_whole_words():
    table = {"rumor": 4, "on": 99}  # 'on' must not match inside other words
    weights = find_weighted_frequencies(
        ["Rumors travel.", "Information matters."], table
    )
    assert weights["Rumors travel."] == 4
    assert weights["Information matters."] == 0
