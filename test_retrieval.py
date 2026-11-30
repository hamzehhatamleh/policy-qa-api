from models import ChunkDB
from retrieval import score, search, tokenize


def test_tokenize_removes_stop_words_and_punctuation():
    words = tokenize("How many vacation days do I get?")
    assert words == {"vacation", "days", "get"}


def test_score_counts_shared_words():
    assert score("vacation days", "21 days of paid vacation per year.") == 2


def test_search_returns_best_chunk_first_and_skips_zero():
    chunks = [
        ChunkDB(text="The office is closed on Fridays."),
        ChunkDB(text="Every full-time employee gets 21 days of paid vacation per year."),
    ]
    results = search("How many vacation days do I get?", chunks)
    assert len(results) == 1
    assert results[0].text == "Every full-time employee gets 21 days of paid vacation per year."


def test_search_respects_top_k():
    chunks = [ChunkDB(text=f"vacation rule number {i}") for i in range(5)]
    results = search("vacation", chunks, top_k=2)
    assert len(results) == 2