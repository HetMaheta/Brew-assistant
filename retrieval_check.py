"""Measure retrieval WITHOUT any API call (free, deterministic):  python -m eval.retrieval_check

For each labelled question, did the top-3 contain at least one expected KB entry (answerable questions),
or did it correctly return nothing (off-topic / unanswerable questions)?
'tuned' = the 15 eval questions I looked at while setting thresholds. 'holdout' = questions written afterwards.
Quote the holdout number, not the tuned one: the tuned one is optimistic.
"""
import json
from pathlib import Path

from app.kb import format_entry, load_entries
from app.retrieval import BM25
from app.llm import est_tokens


def main(verbose=True):
    labels = json.loads((Path(__file__).parent / "retrieval_labels.json").read_text(encoding="utf-8"))
    bm = BM25()
    full_tokens = est_tokens("\n".join(format_entry(e) for e in load_entries()))
    out = {}
    for s in ("tuned", "holdout"):
        rows = [x for x in labels if x["set"] == s]
        hit = ok = 0
        misses, ctx = [], []
        for x in rows:
            res = bm.search(x["q"])
            ids = [e["id"] for e, _ in res]
            ctx.append(est_tokens("\n".join(format_entry(e) for e, _ in res)))
            good = (not ids) if not x["expect"] else bool(set(ids) & set(x["expect"]))
            ok += good
            if not good:
                misses.append((x["q"], x["expect"], ids))
        out[s] = {"n": len(rows), "correct": ok, "avg_context_tokens": round(sum(ctx) / len(ctx), 1), "misses": misses}
    if verbose:
        print(f"Whole KB would be about {full_tokens} tokens of context per question (estimate: characters / 4).\n")
        for s, r in out.items():
            print(f"{s:8s}: {r['correct']}/{r['n']} correct, average retrieved context ~{r['avg_context_tokens']} tokens")
            for q, exp, got in r["misses"]:
                print(f"   MISS: {q!r}  expected {exp or 'nothing'}  got {got or 'nothing'}")
    return out


if __name__ == "__main__":
    main()
