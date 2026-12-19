# Policy Q&A API

An AI assistant that answers employee questions from company policy documents.
It has two ways to answer: a fixed **RAG pipeline** (`/ask`) and a **tool-calling agent with memory** (`/chat`), and an eval that compares them.

Built with FastAPI, PostgreSQL + pgvector, Google Gemini, LangGraph, Docker and pytest.

## How it works

```
documents ──> chunks ──> embeddings ──> PostgreSQL + pgvector
                                              │
question ──> embedding ──> top 3 closest chunks
                                              │
          ┌───────────────────────────────────┴───────────────────────────┐
          │ /ask  (pipeline)                    /chat  (agent)            │
          │ search once → Gemini answers        Gemini decides the steps: │
          │ with sources                        search, calculate, search │
          │                                     again, then answer        │
          └───────────────────────────────────────────────────────────────┘
```

**`/ask`: RAG pipeline**
- Embeds the question and finds the 3 closest chunks.
- If even the closest chunk is too far (`MAX_DISTANCE`), it answers "I don't know" **without calling the LLM**.
- Gemini answers with structured output (answer, answered, source numbers). The API maps the numbers back to document titles, so the sources can't be invented.

**`/chat`: agent (LangGraph)**
- A graph with two nodes: `llm` and `tools`. The model loops through tools until it can answer.
- Tools: `search_policies` and `add`, `subtract`, `multiply`, `divide` (math is done by tools, not by the model).
- A system prompt with rules: always search for policy questions, use only facts from the results, cite the policy, say "I don't know" if the facts aren't there.
- Memory: a checkpointer keeps the conversation per `thread_id`, so follow-ups like "multiply that by 2" work.

## API

| Method | Endpoint | What it does |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/documents` | Upload a document (chunking + embeddings run here) |
| GET | `/documents` | List documents |
| GET | `/documents/{id}` | Get one document |
| DELETE | `/documents/{id}` | Delete a document and its chunks |
| POST | `/search` | Return the closest chunks for a question |
| POST | `/ask` | Answer with the RAG pipeline |
| POST | `/chat` | Answer with the agent (`message` + `thread_id`) |

## Evaluation

`eval.py` sends the same 30 questions to `/ask` and `/chat`: 20 that the documents can answer (including 2 that need two policies) and 10 that they can't (the right answer is "I don't know").
Checks: the expected facts are in the answer, the expected policy is cited, and unanswerable questions are refused.

| | `/ask` | `/chat` |
|---|---|---|
| Answer correct | 20/20 | 20/20 |
| Citation | 20/20 | 20/20 |
| Refusal | 10/10 | 10/10 |
| Avg time | 2.6 s | 3.2 s |

*(One run. Gemini's answers and latency vary between runs.)*

**What the eval showed**
- The first run gave the agent 19/20. Tracing the failed question showed the model searched for a single word ("parking"). The right chunk was the closest one, but its distance was just over the threshold, which had been tuned on full questions for `/ask`.
- In the agent, the threshold doesn't save an LLM call (the model is called anyway), so I removed it from the tool and let the model judge relevance. The full eval was rerun: 20/20, and refusals stayed 10/10.
- On simple lookup questions the pipeline is as accurate as the agent and uses one LLM call instead of two or more. The agent is worth its cost for multi-step questions (calculations, follow-ups), which this eval set doesn't cover yet.

## Run it

```bash
cp .env.example .env          # then add your GEMINI_API_KEY
docker compose up -d --build  # starts Postgres + the API on port 8000
python seed.py                # loads the 8 policy documents from data/
python eval.py                # runs the comparison
```

## Tests

```bash
pytest
```

The tests use a separate SQLite database and fakes for everything that calls Google (embeddings, search, the answerer, and the agent graph), so they're fast, free and don't depend on the model. They run on every push with GitHub Actions.

## Limitations and next steps

- Agent memory is in RAM (`InMemorySaver`), so it's lost on restart. Production would use a database checkpointer.
- The client sends the `thread_id`. In production the server should create it and tie it to the logged-in user.
- No authentication yet.
- The eval uses keyword matching, which can give false passes or false fails. Next: add math and follow-up questions, run it several times, and try an LLM-as-a-judge.  