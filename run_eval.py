"""Run the 15 test questions through each version and save results_<version>.json.

  python -m eval.run_eval                          # all three versions
  python -m eval.run_eval --variants baseline,mine --delay 8

--delay: seconds to wait between calls (not counted in latency). The free Groq tier limits tokens per minute,
and the baseline sends ~1,000+ tokens per question, so use 6-10 on a free tier.
"""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from app import brewbuddy as bb
from app import llm
from eval.metrics import VARIANTS, read_questions

ROOT = Path(__file__).resolve().parent.parent
RUNNERS = {
    "baseline": lambda q: bb.answer_baseline(q),
    "retrieval_only": lambda q: bb.answer_pipeline(q, shortcut=False, routing=False, cache=False, concise=False, guard=False),
    "mine": lambda q: bb.answer_pipeline(q, cache=False),  # cache off: all 15 questions are unique, and a cache would hide real cost
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--delay", type=float, default=0.0)
    a = ap.parse_args()
    qs = read_questions()
    info = llm.info()
    print(f"provider={info['provider']} big={info['big_model']} small={info['small_model']} mock={info['mock']}")
    if info["mock"]:
        print("WARNING: mock mode. These numbers are NOT real measurements. Add an API key to .env first.")
    for v in [x.strip() for x in a.variants.split(",") if x.strip()]:
        out = []
        for i, q in enumerate(qs, 1):
            r = RUNNERS[v](q)
            r.update({"index": i, "variant": v})
            out.append(r)
            print(f"[{v}] {i:2d}/{len(qs)} route={r['route']:<14} model={r['model']:<24} in={r['input_tokens']:<5} out={r['output_tokens']:<4} {r['latency_s']}s")
            time.sleep(a.delay)
        (ROOT / f"results_{v}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    (ROOT / "eval" / "run_meta.json").write_text(json.dumps({**info, "ran_at": datetime.now().isoformat(timespec="seconds")}, indent=1))
    print("Saved. Next: open the web app > Results tab to mark good/bad answers, then: python -m eval.report")


if __name__ == "__main__":
    main()
