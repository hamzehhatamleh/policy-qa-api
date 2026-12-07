import json
import httpx


with open("data/eval_questions.json", "r", encoding="utf-8") as file:
    data = json.load(file)


all_first_distances = []
for d in data:
    found = httpx.post("http://127.0.0.1:8000/search", json={"question": d["question"]}, timeout=60)

    if found.status_code != 200:
        print(d["id"], "error", found.status_code)
        continue

    first_distance = found.json()[0]["distance"]
    all_first_distances.append((first_distance, d["id"], d["answerable"]))


sorted_distances = sorted(all_first_distances, key=lambda x: x[0])
for dist, item_id, answerable in sorted_distances:
    print(f"{dist:.3f}  {item_id}  {'answerable' if answerable else 'NOT answerable'}")