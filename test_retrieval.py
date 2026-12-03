from fastapi import Depends

from database import get_db
from models import ChunkDB
from retrieval import score, search, tokenize


def test_tokenize_removes_stop_words_and_punctuation():
    words = tokenize("How many vacation days do I get?")
    assert words == {"vacation", "days", "get"}


def test_score_counts_shared_words():
    assert score("vacation days", "21 days of paid vacation per year.") == 2


