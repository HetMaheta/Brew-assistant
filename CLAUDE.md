# Project context for AI coding tools (Claude Code / Cursor / Codex)

## What this project is
"Daily Brew" is a made-up D2C coffee brand used in a take-home assignment. Two features:
1. **Brew Buddy** (Part B): an AI support assistant. Goal: cheaper than the baseline without worse answers, proven with numbers.
2. **Support Desk** (Part C): internal "Where is my order?" tool (search, suggested replies, flags) on SQLite.

## Structure
- `baseline.py`: the assignment's starter code. Keep it working; it is the comparison point. Do not delete or "improve" it.
- `app/llm.py` provider client + cost formula; `app/retrieval.py` BM25; `app/router.py` rules; `app/brewbuddy.py` pipelines;
  `app/support/` SQLite + replies; `app/server.py` FastAPI; `web/` UI (vanilla JS, no framework, no build step).
- `eval/` test questions, expected answers, runner, report. `kb/` knowledge base (one file per entry: id, topic, text).
- `pricing.json` model prices (USD per million tokens).

## Run
`python run.py` (UI + API on :8000) | `python -m eval.run_eval --delay 8` | `python -m eval.report` | `python -m unittest discover -s tests -v`

## Conventions
- Python 3.10+, standard library first (only FastAPI + uvicorn as dependencies). Type hints optional, docstrings short.
- Any number shown to a user or put in the README must come from real provider token usage, never invented.
- All text rendered in the UI goes through `textContent` (the `h()` helper). Never use `innerHTML` with data.
- Keep API keys in `.env` (git-ignored). `.env.example` lists the variables.
- Add or change behaviour together with a test in `tests/test_core.py`.

## What NOT to do
- Do not commit `.env`, `data/support.db`, or `data/cache.json`.
- Do not report mock-mode numbers as results. Mock mode is for demos and tests only.
- Do not change `eval/questions.txt` after seeing results to make numbers look better.
- Do not call the LLM to decide routing (it would add cost); keep routing rule-based.
- Do not add heavy dependencies (no vector DB, no frameworks) unless the README explains why.

## Safety and cost rules (added)
- `app/llm.py` enforces a spend limit (`MAX_SPEND_INR`). Do not bypass it or log API keys.
- Every real API call is logged to `data/llm_calls.jsonl`. Keep that behaviour.
- Medical questions must always end up telling the customer to consult a doctor (`router.enforce_doctor_line`).
- Do not tune retrieval on the "holdout" questions in `eval/retrieval_labels.json`; add new fresh ones instead.
