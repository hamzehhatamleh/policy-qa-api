import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
EMBEDDING_DIM = 768

_client = None                      # created on the first real call, not at import


def get_client():
    global _client
    if _client is None:
        _client = genai.Client()    # reads GEMINI_API_KEY only now
    return _client


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []

    try:
        result = get_client().models.embed_content(
            model=EMBEDDING_MODEL,
            contents=texts,
            config={"output_dimensionality": EMBEDDING_DIM},
        )
    except (errors.ServerError, errors.ClientError, ValueError) as e:
        raise RuntimeError(f"Embedding failed: {e}") from e

    vectors = []
    for emb in result.embeddings:
        vectors.append(emb.values)
    return vectors