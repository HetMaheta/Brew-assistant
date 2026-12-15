"""Shared maths for the results table (used by report.py and the web UI)."""
import json
import re
from pathlib import Path

from app import llm

EVAL = Path(__file__).resolve().parent
ROOT = EVAL.parent
VARIANTS = {
    "baseline": "Baseline (whole KB, big model)",
    "retrieval_only": "Retrieval only (top-3 KB, same big model)",
    "mine": "Mine (retrieval + order shortcut + routing + concise)",
}


def read_questions():
    return [q.strip() for q in (EVAL / "questions.txt").read_text(encoding="utf-8").splitlines() if q.strip()]


def read_expected():
    out = {}
    for line in (EVAL / "expected.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(\d+)\.\s*(.*?)\s*=>\s*(.*)$", line)
        if m:
            out[int(m.group(1))] = m.group(3)
    return out


def load_results():
    res = {}
    for v in VARIANTS:
        p = ROOT / f"results_{v}.json"
        if p.exists():
            res[v] = json.loads(p.read_text(encoding="utf-8"))
    return res


def load_scores():
    p = EVAL / "scores.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_score(variant, index, good):
    s = load_scores()
    s.setdefault(variant, {})[str(index)] = good
    (EVAL / "scores.json").write_text(json.dumps(s, indent=1), encoding="utf-8")


def load_judge():
    p = EVAL / "judge_scores.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def load_checks():
    p = EVAL / "checks.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def auto_check(index, answer, checks=None):
    """Keyword hint for one answer: True / False, or None if there is no rule. Not the final score."""
    rule = (checks if checks is not None else load_checks()).get(str(index))
    if not rule:
        return None
    low = answer.lower()
    for group in rule.get("all", []):
        if not any(w.lower() in low for w in group):
            return False
    return not any(w.lower() in low for w in rule.get("none", []))


def cost_of(r):
    """Cost in USD for one answer. Falls back to tokens x price if the stored cost is missing."""
    if r.get("cost_usd") is not None:
        return r["cost_usd"]
    model = r.get("model") or llm.BIG_MODEL
    return llm.cost_usd(model, r["input_tokens"], r["output_tokens"]) or 0.0


def table(results, scores, judge=None):
    rate = llm.usd_inr()
    rows = []
    for v, items in results.items():
        n = len(items)
        sc = scores.get(v, {})
        judged = (judge or {}).get(v, {})
        rows.append({
            "variant": v, "label": VARIANTS[v], "n": n,
            "avg_in": round(sum(r["input_tokens"] for r in items) / n, 1),
            "avg_out": round(sum(r["output_tokens"] for r in items) / n, 1),
            "cost_per_1000_inr": round(sum(cost_of(r) for r in items) / n * 1000 * rate, 2),
            "avg_latency": round(sum(r["latency_s"] for r in items) / n, 2),
            "good": sum(1 for x in sc.values() if x), "scored": len(sc),
            "judge_good": sum(1 for x in judged.values() if x.get("good")) if judged else None,
            "auto_pass": sum(1 for r in items if auto_check(r["index"], r["answer"]) is True),
            "auto_total": sum(1 for r in items if auto_check(r["index"], r["answer"]) is not None),
            "mock": any(r.get("mock") for r in items),
            "llm_calls": sum(1 for r in items if r.get("route") not in ("order_shortcut", "cache")),
        })
    return rows
