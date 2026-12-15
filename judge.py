"""BONUS: LLM-as-judge. Asks the big model to mark each answer good/bad against the expected line.
Treat it as a second opinion next to your own hand scores; judges can be wrong too.
  python -m eval.judge
"""
import json
import re

from app import llm
from eval.metrics import EVAL, load_results, read_expected, read_questions

PROMPT = """You are a strict reviewer for a coffee brand's support assistant.
Question: {q}
What a good answer must contain: {exp}
Assistant's answer: {ans}
Rules: good only if it contains the key facts, invents nothing, gives no medical advice, and is polite.
Reply with ONLY JSON: {{"good": true or false, "reason": "<max 15 words>"}}"""


def main():
    qs, exp, out = read_questions(), read_expected(), {}
    for v, items in load_results().items():
        out[v] = {}
        for r in items:
            i = r["index"]
            res = llm.chat("You output only JSON.", PROMPT.format(q=qs[i - 1], exp=exp.get(i, ""), ans=r["answer"]), model=llm.BIG_MODEL, max_tokens=80, temperature=0)
            m = re.search(r"\{.*\}", res["text"], re.S)
            try:
                out[v][str(i)] = json.loads(m.group(0)) if m else {"good": False, "reason": "unparseable"}
            except json.JSONDecodeError:
                out[v][str(i)] = {"good": False, "reason": "unparseable"}
            print(v, i, out[v][str(i)])
    (EVAL / "judge_scores.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
