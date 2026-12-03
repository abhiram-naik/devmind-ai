from textstats import top_words, word_count, words


def test_word_count_simple():
    assert word_count("the quick brown fox") == 4


def test_words_ignore_case_and_punctuation():
    assert words("Hello, hello! World.") == ["hello", "hello", "world"]


def test_words_keep_apostrophes():
    assert words("Don't stop") == ["don't", "stop"]


def test_top_words_counts_case_insensitively():
    assert top_words("The cat and the hat. THE end.", 1) == [("the", 3)]


def test_top_words_breaks_ties_alphabetically():
    assert top_words("b a c b a c", 3) == [("a", 2), ("b", 2), ("c", 2)]
