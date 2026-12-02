import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
EMBEDDING_DIM = 768

client = genai.Client()


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []

    try:
        result = client.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=texts,
            config={"output_dimensionality": EMBEDDING_DIM},
        )
    except (errors.ServerError, errors.ClientError) as e:
        raise RuntimeError(f"Embedding failed: {e}") from e

    vectors = []
    for emb in result.embeddings:
        vectors.append(emb.values)
    return vectors


if __name__ == "__main__":
    vectors = embed_texts(["hello", "vacation policy", "laptops"])
    print(len(vectors), len(vectors[0]))   # expect: 3 768
    print(embed_texts([]))                 # expect: []