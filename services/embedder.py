from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIM = 768

_client = None


def get_client():
    global _client
    if _client is None:
        _client = genai.Client()
    return _client


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    try:
        response = get_client().models.embed_content(
            model=EMBEDDING_MODEL,
            contents=texts,
            config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_DIM),
        )
    except (errors.ClientError, errors.ServerError) as e:
        raise RuntimeError(f"Embedding failed: {e}") from e
    return [embedding.values for embedding in response.embeddings]