import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors
from pydantic import BaseModel, ValidationError

load_dotenv()

MODELS = [os.getenv("GEMINI_MODEL"), "gemini-3.5-flash", "gemini-3.8-flash"]

_client = None                      # created on the first real call, not at import


def get_client():
    global _client
    if _client is None:
        _client = genai.Client()    # reads GEMINI_API_KEY only now
    return _client


class AnswerOut(BaseModel):
    answer: str
    answered: bool
    source_numbers: list[int]


def build_prompt(question: str, chunks: list) -> str:
    lines = []
    for number, chunk in enumerate(chunks, start=1):
        lines.append(f"[{number}] {chunk.text}")
    documents = "\n".join(lines)

    return f"""You answer employee questions using ONLY the company documents below.

Rules:
- If the documents contain the answer, answer briefly and set answered to true.
- If they do not contain the answer, set answered to false and say you don't know.
- In source_numbers, list the numbers of the documents you used.

Documents:
{documents}

Question: {question}"""


def answer_question(question: str, chunks: list, models: list = MODELS) -> AnswerOut:
    prompt = build_prompt(question, chunks)

    for model in models:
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

        except errors.ClientError:
            print(f"model {model} is rate limited or rejected the request")
        except errors.ServerError:
            print(f"model {model} is busy")
        except ValidationError as e:
            print(f"model {model} returned bad data: {e}")
        except ValueError:
            print("no Gemini API key configured")
            break                    # no point trying other models without a key

    raise RuntimeError("All models failed")