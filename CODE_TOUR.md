# Code tour: know this before the live round

You must be able to explain every file. Read in this order.

## 1. `app/llm.py` (the only file that talks to an AI provider)
- `chat(system, user, model, max_tokens)` returns the text and the **token counts the provider reports**, plus cost and latency.
- Three API shapes: OpenAI-compatible (Groq/OpenAI), Gemini, Anthropic. `mock` is offline for demos.
- `_post` retries on 429/5xx. It measures only the successful request, so `latency_s` never includes sleeping, and returns the waiting time separately.
- Cost: `(tokens_in x price_in + tokens_out x price_out) / 1,000,000`, prices from `pricing.json`.

## 2. `baseline.py` and `app/brewbuddy.py`
- Baseline: load **every** KB file, put it in the system prompt, call the big model.
- Pipeline: cache, then order shortcut, then retrieval, then model routing, then concise answer. Each step can be switched off, which is how `eval/run_eval.py` makes the "retrieval only" ablation.

## 3. `app/retrieval.py` (BM25)
- Tokenise, remove stop words, light stemming. For each KB entry: score = sum over query words of `idf(word) x tf x (k1+1) / (tf + k1 x (1 - b + b x doclen/avgdoclen))`.
- Rare words (high idf) matter more; very long entries are penalised (b). `min_score` and `min_ratio` drop weak matches, so off-topic questions retrieve nothing.
- Hinglish: a small dictionary adds English keywords ("kitne din chalega" adds days/last/fresh/storage).

## 4. `app/router.py`
Regex rules: order-status detection, medical, angry (words, capitals, "!!"), Hinglish markers. Big model only when one of the last three is true.

## 5. `app/support/` (Part C)
- `seed.py`: deterministic data generator (statuses depend on order age so a few old orders are "stuck in shipped").
- `db.py`: schema, indexes, `search()` (phone / order ID / AWB, then all that customer's orders), `delayed_orders()`, `multi_ticket_customers()`, `open_tickets()`.
- `replies.py`: template per status, extra text for delayed orders and refund requests.
- Bug found by the tests: the SQL used exact timestamps while the per-order flag used whole days, so orders 7 days + a few hours old were listed but not flagged. Both now use exact time.

## 6. `web/app.js`
`h()` builds DOM safely (`textContent`, no `innerHTML` with data). Three tabs; each loads its own data from `/api/...`.

## 7. Newer pieces (know these too)
- **Budget guard** (`llm.py`): before every real call, `_check_budget()` compares the running total in `data/spend.json` with `MAX_SPEND_INR`. After every call `_record()` adds the cost and appends a line to `data/llm_calls.jsonl`. Mock calls are never recorded.
- **Guardrail** (`router.enforce_doctor_line`): deterministic check after the model answers a medical question. It is part of "mine" only, so the "retrieval only" row stays a clean comparison.
- **Small talk shortcut**: exact greetings/thanks only (regex `^...$`), so "hi, how long does cold brew last?" still goes to retrieval.
- **`eval/retrieval_check.py`**: labelled questions, split into "tuned" and "holdout". Quote the holdout number.
- **`eval/checks.json`**: keyword hints shown beside answers; the final good/bad is still your hand score.
- **Priority score** (`db._priority`): delayed +3, repeat tickets +2, refund wording +1, waiting over 24 h +1.
- **AI polish** (`support/polish.py`): small model rewrite; rejected if an order ID or AWB disappears (a simple fact-preservation check).

## Questions you should be able to answer
1. Why BM25 and not embeddings? (Small KB, same vocabulary, free, no extra API, easy to explain. Embeddings help when wording differs a lot.)
2. How do you know quality did not drop? (Hand scoring against written expected answers; 15 questions is small, so I also looked at each failure.)
3. Where does the saving come from? (Look at "retrieval only" vs "mine": retrieval cuts input tokens; routing cuts price per token; the shortcut removes calls.)
4. Why did "mine" add a style prompt if the goal is fewer tokens? (It adds some input tokens but shortens output and keeps answers consistent; the table shows the net effect.)
5. What is a token-per-minute limit and what did you do about it? (`--delay`, retry with Retry-After, latency excludes waiting.)
6. What happens with 1 lakh orders? (Indexes: B-tree lookups, O(log n); show the benchmark.)
7. Why SQLite? (Zero setup, indexes, one file; for many concurrent writers use Postgres.)
8. What would you change if the KB had 5,000 entries? (Same BM25 with an inverted index, or embeddings plus a vector index; reranking.)
9. What can go wrong with order-status detection? (False positives such as "how long does delivery take?"; tests cover that; a classifier would be next.)
10. What is the risk of the cache? (Stale answers after the KB changes; clear it on KB edits.)
11. Why are threshold values risky? (Tuned on the same 15 questions; need a separate test set.)
12. Reading code: be ready to trace `answer_pipeline("My order hasn't arrived.")` and `db.search(conn, "DL883355")` line by line.
13. Why a holdout set? (Thresholds were tuned on the 15 questions, so the score on them is optimistic. 28/30 on fresh questions is more honest.)
14. What do the two retrieval misses teach you? (Hinglish coverage is hand-built, and a single shared word can pull an irrelevant entry. Fix with more synonyms or embeddings, then re-label fresh questions.)
15. Why a budget guard? (A loop or a refresh bug could burn the free credit or your money; the limit is enforced in code, not by memory.)
16. Why is the guardrail rule-based? (Cheap, predictable, testable, no extra tokens.)
