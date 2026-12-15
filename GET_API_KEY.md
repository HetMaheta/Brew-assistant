# How to get an API key (free options)

You only need **one**. The assignment says total spend should be well under ₹200; both options below have a free tier.

## Option 1 (recommended): Groq, free, no credit card
1. Go to **https://console.groq.com** and sign up (Google or email).
2. Open **API Keys** (https://console.groq.com/keys) and click **Create API Key**. Give it a name, copy the key (you only see it once).
3. In the project folder: `cp .env.example .env` (Windows: copy the file and rename it to `.env`).
4. Open `.env` and set `GROQ_API_KEY=` followed by your key (no quotes, no spaces).
5. Restart the app (`python run.py`). The top-right chip should say **Live: groq**.

Defaults used: `llama-3.3-70b-versatile` (big, for the baseline) and `llama-3.1-8b-instant` (small). Groq's list prices when this was written: 8B at $0.05 in / $0.08 out per million tokens; 70B at $0.59 in / $0.79 out. Check https://groq.com/pricing for the current prices and update `pricing.json` if they changed.

Free-tier limits (they change; see https://console.groq.com/docs/rate-limits): roughly 30 requests per minute and a limit on **tokens per minute**. The baseline sends about 1,000+ tokens per question, so run the evaluation with a delay: `python -m eval.run_eval --delay 8`. If you still get HTTP 429, the client waits and retries by itself (retry time is not counted in latency).

## Option 2: Google Gemini, free tier
1. Go to **https://aistudio.google.com**, sign in with a Google account, click **Get API key**, then **Create API key**.
2. Put it in `.env` as `GEMINI_API_KEY=...`.
3. Model names change often. Open Google AI Studio, pick a current "Flash" and "Flash-Lite" model, and set `BIG_MODEL=` and `SMALL_MODEL=` in `.env`. Add their prices to `pricing.json` (see https://ai.google.dev/gemini-api/docs/pricing). The free tier has request-per-minute and per-day limits that Google changes from time to time.

## Other providers (paid)
`OPENAI_API_KEY` or `ANTHROPIC_API_KEY` also work. Set `BIG_MODEL` / `SMALL_MODEL` and add the prices to `pricing.json` (or set `PRICE_IN_USD_PER_M` and `PRICE_OUT_USD_PER_M`).

## Safety
- Never paste a key into code, README, screenshots or the video. `.env` is already in `.gitignore`.
- Before pushing to GitHub run `git status` and confirm `.env` is not listed.
- If a key leaks, delete it in the provider's console and create a new one.

## Check that it works
`python run.py`, open the app, ask "How long does cold brew last?". The answer chips show the model name and token counts. If you see an error bubble, the message tells you what is wrong (usually a missing or wrong key).
