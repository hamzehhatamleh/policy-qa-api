import json
import httpx


with open("data/eval_questions.json", "r", encoding="utf-8") as file:
    data = json.load(file)

hits = 0
answerable = 0

for d in data:
    if not d["answerable"]:            # retrieval only applies to answerable questions
        continue
    answerable += 1

    found = httpx.post("http://127.0.0.1:8000/search", json={"question": d["question"]}, timeout=60)

    if found.status_code != 200:
        print(d["id"], "error", found.status_code)
        continue

    titles = [hit["title"] for hit in found.json()]

    hit = True
    for source in d["expected_sources"]:
        if source not in titles:
            hit = False

    if hit:
        hits += 1

    print(d["id"], hit)

print("Retrieval hit:", hits, "/", answerable)