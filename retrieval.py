import re

STOP_WORDS = {
    "a", "an", "the", "is", "are", "am", "do", "does", "did", "i", "you", "we",
    "my", "your", "of", "to", "in", "on", "at", "for", "and", "or", "can",
    "how", "what", "when", "where", "who", "why", "many", "much", "it", "be",
}


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    filtered_words = [word for word in words if word not in STOP_WORDS]
    return set(filtered_words)


def score(question: str, chunk_text: str) -> int:
    question_words = tokenize(question)
    chunk_words = tokenize(chunk_text)

    common = 0
    for word in question_words:
        if word in chunk_words:
            common += 1
    return common


def search(question: str, chunks: list, top_k: int = 3) -> list:
    my_list = []

    for chunk in chunks:
        chunk_score = score(question, chunk.text)        # fix 2: .text
        if chunk_score > 0:                              # fix 3: skip score 0
            my_list.append((chunk, chunk_score))         # fix 1: one tuple

    s = sorted(my_list, key=lambda pair: pair[1], reverse=True)

    return [pair[0] for pair in s[:top_k]]               # fix 4: chunks only


if __name__ == "__main__":
    from models import ChunkDB

    question = "How many vacation days do I get?"
    chunks = [
        ChunkDB(text="Every full-time employee gets 21 days of paid vacation per year."),
        ChunkDB(text="Employees may work from home up to 2 days per week."),
        ChunkDB(text="Travel expenses are reimbursed within 30 days."),
        ChunkDB(text="The office is closed on Fridays."),
    ]

    for chunk in search(question, chunks, top_k=2):
        print(score(question, chunk.text), "→", chunk.text)