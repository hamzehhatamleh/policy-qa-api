import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors
from pydantic import BaseModel, ValidationError

load_dotenv()

MODELS = [os.getenv("GEMINI_MODEL"), "gemini-3.5-flash", "gemini-3.8-flash"]

_client = None


def get_client():
    global _client
    if _client is None:
        _client = genai.Client()
    return _client


class AnswerOut(BaseModel):
    answer: str
    answered: bool
    source_numbers: list[int]


def build_prompt(question, chunks):
    numbered = ""
    for n, chunk in enumerate(chunks, start=1):
        numbered += f"[{n}] {chunk.text}\n\n"

    return (
        "You answer questions about company policies.\n"
        "Rules:\n"
        "- Use ONLY the documents below.\n"
        "- If the answer is in the documents, set answered to true.\n"
        "- If it is not, set answered to false and say you don't know.\n"
        "- In source_numbers, list the numbers of the documents you used.\n\n"
        f"Documents:\n{numbered}"
        f"Question: {question}"
    )


def answer_question(question, chunks) -> AnswerOut:
    prompt = build_prompt(question, chunks)
    for model in MODELS:
        try:
            response = get_client().models.generate_content(
                model=model,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": AnswerOut,
                },
            )
            return AnswerOut.model_validate_json(response.text)
        except (errors.ClientError, errors.ServerError, ValidationError) as e:
            print(f"Model {model} failed: {e}")
    raise RuntimeError("All models failed")