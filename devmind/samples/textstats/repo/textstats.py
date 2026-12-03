"""Word statistics for short pieces of text."""

from collections import Counter


def words(text: str) -> list[str]:
    """Split text into words."""
    return text.split()


def word_count(text: str) -> int:
    return len(words(text))


def top_words(text: str, n: int = 3) -> list[tuple[str, int]]:
    """The n most common words with their counts, most common first."""
    return Counter(words(text)).most_common(n)
