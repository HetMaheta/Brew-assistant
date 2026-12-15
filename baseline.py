# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
# Starter code from the assignment. Changes made (all marked "CHANGED"):
#   1. call_llm is plugged into app/llm.py (any provider).
#   2. latency excludes time spent waiting after rate-limit (429) retries, so timings stay fair.
import glob, os, time, json

from app import llm

HERE = os.path.dirname(os.path.abspath(__file__))


def load_kb():
    text = ""
    for path in sorted(glob.glob(os.path.join(HERE, "kb", "*"))):  # CHANGED: absolute path
        text += open(path, encoding="utf-8").read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew
coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you
are not sure and offer to connect the customer to the support team.
Never give medical advice.
KNOWLEDGE BASE:
{kb}
"""


def call_llm(system, user):
    """Must return: (answer_text, input_tokens, output_tokens). CHANGED: uses the big model, like the real baseline."""
    r = llm.chat(system, user, model=llm.BIG_MODEL, max_tokens=500)
    return r["text"], r["input_tokens"], r["output_tokens"]


def answer(question):
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    waited = llm.last_call.get("retry_wait_s", 0)  # CHANGED
    return {"question": question, "answer": text,
            "input_tokens": tok_in, "output_tokens": tok_out,
            "latency_s": round(time.time() - start - waited, 2)}


if __name__ == "__main__":
    questions = [q.strip() for q in open(os.path.join(HERE, "eval", "questions.txt"), encoding="utf-8") if q.strip()]
    results = [answer(q) for q in questions]
    json.dump(results, open("results_baseline.json", "w"), indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
