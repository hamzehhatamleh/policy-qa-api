import os
from dotenv import load_dotenv
from google import genai
from google.genai import errors
from pydantic import BaseModel, ValidationError

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODELS = [os.getenv("GEMINI_MODEL"), "gemini-3.5-flash", "gemini-3.8-flash"]


class AnswerOut(BaseModel):
    answer: str
    answered: bool
    source_numbers: list[int]



# lines = [
#     "[1] Unused vacation days can be carried over to the next year, up to a maximum of 5 days.",
#     "[2] Every full-time employee gets 21 days of paid vacation per year.",
#     "[3] Vacation requests must be submitted at least two weeks in advance.",
# ]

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
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": AnswerOut,
                },
            )
            # response.text = '{"answer": "Yes, unused vacation days can be carried over to the next year, up to a maximum of 5 days.", "answered": true, "source_numbers": [1]}'
            return AnswerOut.model_validate_json(response.text)


        except errors.ClientError:
            print(f"the model{model} is busy now")
        
        except errors.ServerError:
            print(f"model {model} is busy")
            
        except ValidationError as e:
            print(f"model {model} returned bad data: {e}")

    raise RuntimeError("All models failed")


if __name__ == "__main__":
    from models import ChunkDB

    chunks = [
        ChunkDB(text="Unused vacation days can be carried over to the next year, up to a maximum of 5 days."),
        ChunkDB(text="Vacation requests must be submitted at least two weeks in advance."),
    ]
    print(answer_question("Can I carry over unused vacation days?", chunks))
    print(answer_question("Can I bring my dog to the office?", chunks))