"""Print the markdown results table for the README. Needs results_*.json and your hand scores (eval/scores.json)."""
from app import llm
from eval.metrics import ROOT, load_judge, load_results, load_scores, table


def main():
    results = load_results()
    if not results:
        print("No results yet. Run: python -m eval.run_eval")
        return
    rows = table(results, load_scores(), load_judge())
    rate = llm.usd_inr()
    head = ["Version", "Avg input tokens", "Avg output tokens", "Est. cost per 1,000 questions (₹)", "Avg latency (s)", "Good answers (out of 15)"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        good = f"{r['good']}/{r['n']}" if r["scored"] == r["n"] else f"{r['good']}/{r['n']} (only {r['scored']} scored)"
        lines.append(f"| {r['label']} | {r['avg_in']} | {r['avg_out']} | {r['cost_per_1000_inr']} | {r['avg_latency']} | {good} |")
    if any(r["judge_good"] is not None for r in rows):
        lines.append("")
        lines.append("LLM-as-judge (bonus): " + ", ".join(f"{r['variant']}={r['judge_good']}/{r['n']}" for r in rows if r["judge_good"] is not None))
    lines += ["", "Keyword auto-check hints (not the final score): " + ", ".join(f"{r['variant']}={r['auto_pass']}/{r['auto_total']}" for r in rows)]
    lines += ["", "Cost formula: cost per answer (USD) = (input_tokens x input_price + output_tokens x output_price) / 1,000,000; "
              f"cost per 1,000 questions (₹) = average cost per answer x 1,000 x {rate} (USD to INR). Token counts come from the provider's response. "
              "Questions answered without an LLM call (order shortcut) count as 0 tokens and ₹0 in the averages."]
    if any(r["mock"] for r in rows):
        lines.insert(0, "**WARNING: these results came from mock mode and are NOT real measurements.**\n")
    text = "\n".join(lines)
    (ROOT / "results.md").write_text(text + "\n", encoding="utf-8")
    print(text)
    print("\n(saved to results.md; paste it into README.md)")


if __name__ == "__main__":
    main()
