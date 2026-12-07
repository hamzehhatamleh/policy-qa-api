# Policy Q&A API

![tests](https://github.com/hamzehhatamleh/policy-qa-api/actions/workflows/python-tests.yaml/badge.svg)

An API that answers employee questions from company policies, and tells you which policy the answer came from.

The company is made up (Nimbus Labs), but the problem is real. Every company has policies that nobody reads, and people end up asking HR the same questions again and again. So I built an API you can just ask: "How many vacation days do I get?"

If the answer isn't in the policies, it says "I don't know" instead of making something up.

![Asking a question](screenshots/ask.png)

## How it works

When you upload a policy, the API splits it into small parts, turns each part into an embedding with Gemini, and saves it in PostgreSQL with pgvector.

When you ask a question, the API turns the question into an embedding too, finds the 3 closest parts, and sends them to Gemini with the question. Gemini answers only from those parts and tells me which ones it used. That's how the API knows the source.

If even the closest part is too far from the question, the API says "I don't know" right away and doesn't call Gemini at all.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| POST | `/documents` | Upload a policy |
| GET | `/documents` | List all policies |
| GET | `/documents/{id}` | Get one policy with its full text |
| DELETE | `/documents/{id}` | Delete a policy |
| POST | `/ask` | Ask a question, get an answer and its sources |
| POST | `/search` | See which policies are closest to a question, with the distance |

![The API docs](screenshots/docs.png)

## Tech

Python, FastAPI, PostgreSQL with pgvector, SQLAlchemy, Alembic, Gemini API, Docker, pytest, GitHub Actions.

## Run it yourself

You need Docker and a free Gemini API key from Google AI Studio.

```
git clone https://github.com/hamzehhatamleh/policy-qa-api.git
cd policy-qa-api
cp .env.example .env
```

Open `.env` and put your Gemini key and a password for the database. Then:

```
docker compose up -d --build
pip install httpx
python seed.py
```

`seed.py` uploads the 8 policies. Now open http://127.0.0.1:8000/docs and try `/ask`.

## Tests

```
pytest
```

12 tests. They don't call Gemini at all, I replaced it with fake functions, so they run fast and don't need an API key. GitHub Actions runs them on every push.

## Does it actually work?

I didn't want to just say "it works", so I built a small exam: 30 questions, 20 that can be answered from the policies and 10 that can't.

Results: retrieval 20/20, answer 20/20, citation 20/20, refusal 10/10.

The full story is in [RESULTS.md](RESULTS.md), including a real bug the exam caught and why picking the "I don't know" threshold was harder than I expected.

## What I would add next

- A login so only admins can upload or delete policies
- Deploy it online with a live link
- Test it on longer, real policies, where each policy splits into many parts

Hamzeh Hatamleh