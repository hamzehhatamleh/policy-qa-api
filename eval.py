import json
import time
import uuid

import httpx

BASE_URL = "http://127.0.0.1:8000"
REFUSAL_PHRASES = ["i don't know", "couldn't find"]

with open("data/eval_questions.json", encoding="utf-8") as file:
    data = json.load(file)


def facts_ok(answer, expected_facts) -> bool:
    """Every group needs at least one of its options in the answer."""
    answer_lower = answer.lower()
    for group in expected_facts:
        group_ok = False
        for option in group:
            if option.lower() in answer_lower:
                group_ok = True
        if not group_ok:
            return False
    return True


def refused(answer) -> bool:
    """Did the answer say it doesn't know?"""
    answer_lower = answer.lower().replace("’", "'")   # Gemini(Ai Models generally) sometimes uses a curly apostrophe
    for phrase in REFUSAL_PHRASES:
        if phrase in answer_lower:
            return True
    return False


def post_timed(url, body):
    """Returns (json or None, seconds)."""
    start = time.perf_counter()
    response = httpx.post(url, json=body, timeout=60)
    seconds = time.perf_counter() - start
    if response.status_code != 200:
        print("   error", response.status_code, url)
        return None, seconds
    return response.json(), seconds


scores = {
    "ask":  {"correct": 0, "citation": 0, "refusal": 0, "time": 0.0, "errors": 0},
    "chat": {"correct": 0, "citation": 0, "refusal": 0, "time": 0.0, "errors": 0},
}
answerable = 0
unanswerable = 0

for d in data:
    if d["answerable"]:
        answerable += 1
    else:
        unanswerable += 1

    ask, ask_time = post_timed(f"{BASE_URL}/ask", {"question": d["question"]})
    chat, chat_time = post_timed(
        f"{BASE_URL}/chat",
        {"message": d["question"], "thread_id": str(uuid.uuid4())},
    )
    scores["ask"]["time"] += ask_time
    scores["chat"]["time"] += chat_time
    print(d["id"], f"ask {ask_time:.1f}s | chat {chat_time:.1f}s")

    # same checks for both endpoints
    for name, result in [("ask", ask), ("chat", chat)]:
        s = scores[name]

        if result is None:
            s["errors"] += 1
            continue

        answer = result["answer"]

        # unanswerable: it must refuse
        if not d["answerable"]:
            if refused(answer):
                s["refusal"] += 1
            else:
                print("  ", name, "❌ answered when it should refuse:", answer[:150])
            continue

        # answerable: right facts?
        if facts_ok(answer, d["expected_facts"]):
            s["correct"] += 1
        else:
            print("  ", name, "❌ answer:", answer[:150])

        # answerable: right sources?
        if name == "ask":
            cited_in = result["sources"]          # /ask gives a list of titles
        else:
            cited_in = answer                     # /chat only has the text
        cited = True
        for source in d["expected_sources"]:
            if source not in cited_in:
                cited = False
        if cited:
            s["citation"] += 1
        else:
            print("  ", name, "❌ citation: expected", d["expected_sources"])

    time.sleep(10)    # the agent makes ~3 Gemini calls per question

total = len(data)
print("=" * 40)
print(f"{'':16}{'/ask':>8}{'/chat':>8}")
print(f"{'Answer correct':16}{scores['ask']['correct']:>5}/{answerable}{scores['chat']['correct']:>5}/{answerable}")
print(f"{'Citation':16}{scores['ask']['citation']:>5}/{answerable}{scores['chat']['citation']:>5}/{answerable}")
print(f"{'Refusal':16}{scores['ask']['refusal']:>5}/{unanswerable}{scores['chat']['refusal']:>5}/{unanswerable}")
print(f"{'Avg time (s)':16}{scores['ask']['time'] / total:>8.1f}{scores['chat']['time'] / total:>8.1f}")
print(f"{'Errors':16}{scores['ask']['errors']:>8}{scores['chat']['errors']:>8}")