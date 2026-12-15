# Daily Brew: Brew Buddy (Part B) + "Where is my order?" tool (Part C)

Take-home submission for the Tech Intern assignment. Plain Python (standard library + FastAPI) and vanilla HTML/CSS/JS: no build step, no heavy dependencies.

| Part | What | Where |
|---|---|---|
| **B (mandatory)** | Brew Buddy assistant made cheaper, measured against the baseline | `app/`, `baseline.py`, `kb/`, `eval/` |
| **C** | Support desk: order search, suggested replies, priority queue, flags, SQLite | `app/support/`, `web/`, `data/` |

## Run it in under 5 minutes

| Windows | macOS / Linux |
|---|---|
| `setup.bat` (once), edit `.env`, then `start.bat` | `bash setup.sh` (once), edit `.env`, then `bash start.sh` |

Manual: `python -m venv .venv`, activate it, `pip install -r requirements.txt`, copy `.env.example` to `.env`, paste ONE API key (see `docs/GET_API_KEY.md`), then `python run.py` and open http://127.0.0.1:8000.

No key yet? It still runs in **demo mode** (canned answers, estimated tokens). Demo numbers are never real measurements.
Python 3.10+. Tests need no key: `python -m unittest discover -s tests -v` (also run by GitHub Actions on every push).

## How it fits together

```mermaid
flowchart LR
  Q[Customer question] --> C{Cache hit?}
  C -- yes --> A[Answer, 0 tokens]
  C -- no --> S{Greeting or 'where is my order'?}
  S -- yes --> F[Fixed reply, no LLM call]
  S -- no --> R[BM25: top 1-3 KB entries]
  R --> M{Medical, angry or Hinglish?}
  M -- yes --> B[Big model]
  M -- no --> L[Small model]
  B --> G[Guardrail: medical answers must say 'consult your doctor']
  L --> G
  G --> A2[Answer + tokens + cost + sources]
```

*Add 2-3 screenshots here (chat with Compare on, Results tab, Support Desk) before submitting.*

## Part B: Brew Buddy, cheaper and (hopefully) not worse

**Knowledge base:** `kb/` has the 5 given entries plus 15 of my own (brewing, storage, caffeine, products, offers, orders, returns, payments, allergens): 20 in total.

**Baseline:** `baseline.py` is the given starter code with `call_llm` connected to any provider (`app/llm.py`). It sends all 20 entries to the big model on every question. Two small changes, both marked `CHANGED`: absolute KB path, and latency excludes time spent sleeping after a rate-limit (429) retry.

**What I changed (`app/brewbuddy.py`)** and why:

| Step | What it does | Why |
|---|---|---|
| Retrieval | BM25 (written from scratch, `app/retrieval.py`) sends only the top 1-3 relevant KB entries | The KB is small and customers use the entries' own words, so keyword search is free, fast and explainable. No embedding API cost. A small word map handles Hinglish. |
| Shortcuts | Greetings/thanks and "where is my order?" get a fixed reply, no LLM call | The LLM adds cost and no value there. Order status needs the support team anyway (kb-004). |
| Model routing | Small model by default; big model for medical, angry or Hinglish questions | Easy questions do not need an expensive model; risky ones keep the strong one. |
| Concise style | Shorter style rules and lower `max_tokens` | Output tokens cost more than input tokens. |
| Guardrail | If a medical question's answer forgot "consult your doctor", that line is added | The rules say never give medical advice; a deterministic safety net is cheaper and more reliable than hoping the model remembers. |
| Cache | Near-identical questions reuse the stored answer | Repeats cost 0. **Off** during evaluation (all 15 questions are unique; a cache would hide real cost). |
| Budget guard | `MAX_SPEND_INR` (default ₹150): the app refuses AI calls once the running total reaches it | The assignment says spend must stay well under ₹200. Every real call is also logged to `data/llm_calls.jsonl` (tokens, cost, latency). |

`eval/run_eval.py` runs three versions so the saving is attributed honestly: **Baseline**, **Retrieval only** (baseline prompt and big model, just fewer KB entries) and **Mine** (everything above).

### Test set and scoring
`eval/questions.txt`: 15 questions (2 medical, 1 off-topic, 1 angry customer, 2 Hinglish, 1 the KB cannot answer, plus brewing, storage, caffeine, offers, delivery, cancellation). `eval/expected.md`: one line per question describing a good answer. I marked every answer good or bad by hand (Results tab) against those lines. `eval/checks.json` holds keyword hints that show next to each answer ("keywords ok / missing") to speed this up; they are hints, not the score.

### Measured without any API call: does retrieval find the right entry?
`python -m eval.retrieval_check` tests retrieval on 44 labelled questions. 14 are the eval questions I looked at while setting thresholds ("tuned"). **30 were written afterwards ("holdout") and measured on the first run**:

| Set | Correct | Average retrieved context |
|---|---|---|
| tuned (14) | 14/14 | ~88 tokens |
| holdout (30) | **28/30** | ~80 tokens (the whole KB is ~900; estimates, characters / 4) |

The 2 misses I deliberately left unfixed so the holdout number stays honest: a Hinglish question ("ghar par" is not in my word map, so it fetched the instant-coffee entry instead of the cold-brew one) and "Do you sell coffee machines?" (the word "machines" matched an unrelated entry, so the model gets irrelevant context and has to say it is not sure). These are the first things I would fix next.

### Results (real API run)

> **TODO before submitting:** run with a real key, score by hand, then paste the output of `python -m eval.report` here. Do not submit demo-mode numbers.
>
> ```bash
> python -m eval.run_eval --delay 8     # the delay keeps free-tier tokens-per-minute limits happy
> # open the Results tab, mark each answer Good / Bad
> python -m eval.report                 # prints the table + cost formula, saves results.md
> ```

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---|---|---|---|---|
| Baseline | | | | | |
| Retrieval only | | | | | |
| Mine | | | | | |

Cost formula: `cost per answer (USD) = (input_tokens x input_price + output_tokens x output_price) / 1,000,000`; then average x 1,000 x USD-INR rate. Prices are in `pricing.json` (Groq prices checked on groq.com/pricing). Token counts come from each provider's response. Total real spend for this project: ₹__ (see the chip in the app or `data/spend.json`).

What I noticed: *(3-4 lines in your own words after you see real numbers: where the saving came from, whether quality dropped, which questions failed and why.)*

## Part C: "Where is my order?" support desk

Open the **Support Desk** tab. `data/orders.csv` has 1,000 rows (the 4 given rows kept exactly, 996 generated by `python -m app.support.seed`, deterministic) and `data/tickets.csv` has 37 tickets. Data is loaded into SQLite (`data/support.db`, created automatically).

1. **Search** by phone number, order ID or AWB: the customer's orders, newest first, matched order highlighted.
2. **Suggested reply** for every open ticket from the customer's latest order status (packed / shipped / delivered / returned), plus extra lines for delayed orders, refund, cancellation and damaged-item requests. Editable before sending. Templates keep it free and predictable; an optional **Improve with AI** button rewrites it with the small model and refuses the rewrite if order IDs or AWB numbers were dropped.
3. **Flags:** shipped more than 7 days ago and not delivered; customers with more than 1 open ticket. Shown as badges, filters and an overview panel, with a **CSV download** of delayed orders.
4. **Priority queue:** tickets are sorted by an explainable score (delayed shipment +3, repeat tickets +2, refund / not-received wording +1, waiting over 24 h +1). Hover a ticket to see why.

### Would search still be fast with 1 lakh orders? Yes.
Indexes turn each search into a B-tree lookup, O(log n), instead of scanning every row: `PRIMARY KEY(order_id)`, `INDEX(customer_phone, created_at DESC)` (a customer's orders come out already newest-first, no sorting), `INDEX(awb)`, `INDEX(status, created_at)` for the delayed flag. `python -m app.support.benchmark` builds 100,000 rows and times searches with and without indexes. One example run: about 3.5 ms without indexes vs about 0.01 ms with; replace with your own numbers.

### Assumptions
- The CSV has no shipped date, so **`created_at` is used as the order's age**. "Shipped more than 7 days ago" = status `shipped` and placed more than 7 days before the reference time (exact timestamps, not whole days).
- Reference time ("now") defaults to the newest record in the data so the demo stays consistent. Set `USE_REAL_CLOCK=1` or `REFERENCE_NOW=...` to change it.

## Bonus: second country (Dubai)
Design only (see `config/countries.json`). Keep one codebase; put everything country-specific in data: currency, languages, delivery window, support hours, plus a small per-country KB override folder that replaces or adds entries by `id` on top of a shared base KB. The prompt gets the country and currency injected, the reply language follows the customer (English or Arabic), and retrieval searches base + override entries. Prices come from a per-country catalogue, not from KB text. Delivery times and AED prices need real input from operations (placeholders in the file). Arabic gets its own test questions before launch, and the UI needs right-to-left support.

## Limitations (honest list)
- Retrieval thresholds and the Hinglish word map were tuned on the 15 eval questions; the 30-question holdout (28/30) is a better estimate but is still small and written by me.
- Routing and order detection are keyword rules; unusual phrasing slips through.
- The cache is not cleared when the KB changes (`POST /api/cache/clear` or delete `data/cache.json`).
- Hand scoring 15 questions is a small sample: one question changes a score by 6.7 points.
- Free-tier rate limits slow the evaluation but are excluded from measured latency.
- Priority weights and the guardrail wording are my judgement, not tuned on real data.

## What I would do next with another week
Fix the two retrieval misses and grow the labelled set to 100+ real questions; compare embeddings against BM25; add prompt caching for the fixed system prompt; log cost per conversation; connect the support tool to a courier tracking API; let the AI draft replies with the template as fallback; add Part A style product pages for the same brand.

## Project layout
```
app/llm.py          provider client (Groq, Gemini, OpenAI, Claude, mock), cost formula, budget guard, call log
app/retrieval.py    BM25 + Hinglish map           app/router.py     shortcuts, routing, guardrail
app/cache.py        answer cache                  app/brewbuddy.py  baseline + optimised pipelines
app/support/        seed, SQLite layer, replies, AI polish, benchmark
app/server.py       FastAPI API + static UI       web/              index.html, style.css, app.js
eval/               questions, expected, checks, runner, report, retrieval check, optional LLM judge
kb/ data/ tests/ docs/ ai-logs/ config/ CLAUDE.md AI_NOTES.md .github/workflows/tests.yml
```
