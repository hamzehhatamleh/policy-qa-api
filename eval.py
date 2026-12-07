import json
import time

import httpx


with open("data/eval_questions.json", "r", encoding="utf-8") as file:
    data = json.load(file)

hits = 0
answerable = 0
unanswerable = 0
errors = 0
skipped = 0    # how many times the threshold answered without calling Gemini

correct = 0    # how many answers had the right facts
citation = 0   # did Gemini credit the right source?
refusal = 0    # did it say "I don't know" when it should?

for d in data:

    ## ask
    asked = httpx.post("http://127.0.0.1:8000/ask", json={"question": d["question"]}, timeout=60)
    if asked.status_code != 200:
        errors += 1
        print(d["id"], "ask error", asked.status_code)
        result = None                  # no answer to check, but we keep going
    else:
        result = asked.json()
        if "couldn't find this in the company documents" in result["answer"]:
            skipped += 1               # our threshold message, Gemini wasn't called

    time.sleep(5)                      # stay under 15 Gemini calls per minute

    ## unanswerable questions
    if not d["answerable"]:
        unanswerable += 1
        if result is not None:
            model_answer = result["answered"]          # did the model answer while it shouldn't
            if model_answer:
                print(d["id"], "❌ answered when it should refuse:", result["answer"])
            else:
                refusal += 1
        continue

    answerable += 1

    ### search (always runs, even if /ask failed)
    found = httpx.post("http://127.0.0.1:8000/search", json={"question": d["question"]}, timeout=60)

    if found.status_code != 200:
        errors += 1
        print(d["id"], "search error", found.status_code)
    else:
        titles = [hit["title"] for hit in found.json()]

        hit = True
        for source in d["expected_sources"]:
            if source not in titles:
                hit = False

        if hit:
            hits += 1
        else:
            print(d["id"], "❌ retrieval: expected", d["expected_sources"], "got", titles)

    ## answer checks (only if /ask worked)
    if result is not None:
        answer_lower = result["answer"].lower()

        answer_ok = True
        for group in d["expected_facts"]:
            group_ok = False
            for option in group:
                if option.lower() in answer_lower:
                    group_ok = True
            if not group_ok:
                answer_ok = False

        if answer_ok:
            correct += 1
        else:
            print(d["id"], "❌ answer:", result["answer"])

        citation_ok = True
        for source in d["expected_sources"]:
            if source not in result["sources"]:
                citation_ok = False

        if citation_ok:
            citation += 1
        else:
            print(d["id"], "❌ citation: expected", d["expected_sources"], "got", result["sources"])

print("=" * 40)
print("Retrieval hit:  ", hits, "/", answerable)
print("Answer correct: ", correct, "/", answerable)
print("Citation:       ", citation, "/", answerable)
print("Refusal correct:", refusal, "/", unanswerable)
print("Skipped Gemini: ", skipped, "/", len(data))
print("Errors:         ", errors)