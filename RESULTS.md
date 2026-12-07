# Evaluation

I didn't want to just say "it works", so I built a small exam for the API.

**The exam:** 8 company policies and 30 questions. 20 of them can be answered from the policies (2 of those need two different policies). The other 10 can't, like "Can I bring my dog to the office?". I wrote the questions in different words from the policies, so the search has to find the meaning, not the same words.

`eval.py` sends every question to the API and checks 4 things:

- **Retrieval:** did search find the right policy?
- **Answer:** does the answer have the right fact (like "21 days")?
- **Citation:** did it cite the right policy?
- **Refusal:** did it say "I don't know" when the answer isn't in the policies?

**Results:** retrieval 20/20, answer 20/20, citation 20/20, refusal 10/10.

## What the eval caught

- **A real bug.** My first run had 3 errors (500). The logs showed Gemini's free tier limit (15 requests per minute). My code didn't catch that error, so the API crashed. Now it tries the next model, and if all of them fail, it returns 503 instead of crashing.
- **A wrong test.** One question failed, but the answer was actually right. I expected the word "economy", and the model said "business class is not covered". I fixed the test, not the model.

## The threshold experiment

Even for off-topic questions, the API was still calling Gemini just to hear "I don't know". So I measured the distance between each question and its closest policy.

The surprise: there's no clean line. The dog question (0.385) was closer than a real question about password length (0.398). So I couldn't use distance alone to block off-topic questions.

I picked a safe threshold (0.42). Above it, the API says "I don't know" without calling Gemini. All 4 scores stayed the same, and 4 of the 30 questions skipped Gemini and answered in about 0.5 seconds instead of several seconds.

It's only 30 questions, so a real question could land above 0.42 and get refused. That's why I kept the threshold on the safe side, and it can be turned off from `.env`.

## Run it yourself

```
docker compose up -d
python seed.py
python eval.py
python distances.py
```

This is what I got (with `MAX_DISTANCE=0.42`):

```
========================================
Retrieval hit:   20 / 20
Answer correct:  20 / 20
Citation:        20 / 20
Refusal correct: 10 / 10
Skipped Gemini:  4 / 30
Errors:          0
```

And the distances from `distances.py` (closest policy for each question):

```
0.266  q15  answerable
0.275  q06  answerable
0.278  q01  answerable
0.286  q09  answerable
0.288  q02  answerable
0.303  q13  answerable
0.311  q12  answerable
0.312  q19  answerable
0.315  q03  answerable
0.315  q08  answerable
0.317  q17  answerable
0.319  q05  answerable
0.325  q16  answerable
0.330  q10  answerable
0.331  q20  answerable
0.344  q07  answerable
0.347  q04  answerable
0.357  q18  answerable
0.381  q14  answerable
0.385  q26  NOT answerable
0.388  q25  NOT answerable
0.398  q11  answerable
0.402  q21  NOT answerable
0.416  q22  NOT answerable
0.419  q27  NOT answerable
0.419  q23  NOT answerable
0.427  q24  NOT answerable
0.434  q30  NOT answerable
0.452  q29  NOT answerable
0.471  q28  NOT answerable
```

Gemini's answers can change a little between runs, so your numbers might not match exactly.

## What I'd do next

- Use an LLM to grade the answers instead of matching words
- Add more and harder questions
- Save the embedding of each question so it isn't calculated twice