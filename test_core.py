"""Run:  python -m unittest discover -s tests -v     (no API key or network needed)"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LLM_PROVIDER"] = "mock"

from app import router
from app.cache import AnswerCache, normalize
from app.retrieval import BM25
from app.support import db
from app.support.replies import suggest_reply
from eval.metrics import read_expected, read_questions

# which KB entry MUST be among the retrieved ones (None = nothing should be retrieved)
MUST_RETRIEVE = {1: "kb-002", 2: "kb-001", 3: "kb-003", 4: "kb-003", 6: None, 7: "kb-015", 8: "kb-001", 9: "kb-001",
                 10: "kb-005", 11: "kb-012", 12: "kb-004", 13: "kb-007", 14: None, 15: "kb-014"}


class RetrievalTests(unittest.TestCase):
    def test_right_entry_is_retrieved_for_each_eval_question(self):
        bm, qs = BM25(), read_questions()
        for i, want in MUST_RETRIEVE.items():
            ids = [e["id"] for e, _ in bm.search(qs[i - 1])]
            if want is None:
                self.assertEqual(ids, [], f"Q{i} should retrieve nothing, got {ids}")
            else:
                self.assertIn(want, ids, f"Q{i}: {qs[i-1]} -> {ids}")

    def test_never_more_than_three(self):
        self.assertLessEqual(len(BM25().search("cold brew coffee beans storage")), 3)

    def test_eval_files_are_consistent(self):
        self.assertEqual(len(read_questions()), 15)
        self.assertEqual(set(read_expected()), set(range(1, 16)))


class RouterTests(unittest.TestCase):
    def test_order_status_detected(self):
        for q in ["My order hasn't arrived.", "Where is my order?", "Mera order kahan hai?", "Track my parcel", "order status DB10231"]:
            self.assertTrue(router.is_order_status(q), q)

    def test_normal_questions_not_treated_as_order_status(self):
        for q in ["How long does delivery take to Pune?", "Can I cancel my order after placing it?", "Do you deliver to Delhi?",
                  "How do I make cold brew at home?"]:
            self.assertFalse(router.is_order_status(q), q)

    def test_big_model_only_when_needed(self):
        self.assertEqual(router.choose_tier("How do I make cold brew at home?")[0], "small")
        self.assertEqual(router.choose_tier("Is it okay to drink coffee during pregnancy?")[0], "big")
        self.assertEqual(router.choose_tier("Cold brew kitne din chalega?")[0], "big")
        self.assertEqual(router.choose_tier("This is the WORST service ever!! I want my money back NOW!")[0], "big")


class CacheTests(unittest.TestCase):
    def test_near_identical_question_hits(self):
        with tempfile.TemporaryDirectory() as d:
            c = AnswerCache(Path(d) / "c.json")
            c.put("How long does cold brew last after opening?", {"answer": "7 days", "sources": ["kb-001"]})
            self.assertIsNotNone(c.get("how long does the cold brew last after opening"))
            self.assertIsNone(c.get("How do I make cold brew at home?"))
        self.assertEqual(normalize("The Cold Brew?"), normalize("cold   brew"))


class SupportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = db.init_db()

    def test_search_by_phone_orderid_awb_and_newest_first(self):
        for q in ["9876500011", "+91 98765 00011", "DB10231", "dl883201"]:
            r = db.search(self.conn, q)
            self.assertEqual(r["customer"]["phone"], "9876500011", q)
            dates = [o["created_at"] for o in r["orders"]]
            self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertIsNone(db.search(self.conn, "does-not-exist"))

    def test_delay_flag_is_strictly_more_than_7_days_and_shipped_only(self):
        ref = db.ref_now(self.conn)
        flagged = db.delayed_orders(self.conn)
        self.assertTrue(flagged)
        for o in flagged:
            self.assertEqual(o["status"], "shipped")
            self.assertTrue(o["delayed"])
            self.assertGreater(ref - datetime.fromisoformat(o["created_at"]), timedelta(days=7))
        # and nothing that is delivered / packed / returned / shipped recently is flagged
        ids = {o["order_id"] for o in flagged}
        for row in self.conn.execute("SELECT order_id FROM orders WHERE status != 'shipped'"):
            self.assertNotIn(row[0], ids)

    def test_multi_ticket_customers_have_more_than_one_open_ticket(self):
        m = db.multi_ticket_customers(self.conn)
        self.assertTrue(m)
        self.assertTrue(all(x["open_tickets"] > 1 for x in m))

    def test_sample_tickets_get_replies_matching_status(self):
        ts = {t["ticket_id"]: t for t in db.open_tickets(self.conn)}
        self.assertIn("packed", ts["T501"]["suggested_reply"])
        self.assertIn("returned", ts["T502"]["suggested_reply"])

    def test_reply_without_order_asks_for_order_number(self):
        self.assertIn("order number", suggest_reply({"message": "hi"}, None, False, 0))

    def test_about_1000_orders(self):
        self.assertEqual(db.stats(self.conn)["orders"], 1000)


class SafetyAndShortcutTests(unittest.TestCase):
    def test_small_talk_only_for_exact_greetings(self):
        self.assertIsNotNone(router.small_talk_reply("Hello!"))
        self.assertIsNotNone(router.small_talk_reply("thank you"))
        self.assertIsNone(router.small_talk_reply("hi, how long does cold brew last?"))

    def test_doctor_guardrail(self):
        ans, applied = router.enforce_doctor_line("Is coffee ok in pregnancy?", "Yes, it is fine.")
        self.assertTrue(applied)
        self.assertIn("doctor", ans)
        _, applied = router.enforce_doctor_line("Is coffee ok in pregnancy?", "Please ask your doctor.")
        self.assertFalse(applied)
        _, applied = router.enforce_doctor_line("How do I make cold brew?", "Use cold water.")
        self.assertFalse(applied)

    def test_pipeline_shortcuts_make_no_llm_call(self):
        from app import brewbuddy as bb
        for q, route in [("hello", "small_talk"), ("My order hasn't arrived.", "order_shortcut")]:
            r = bb.answer_pipeline(q, cache=False)
            self.assertEqual((r["route"], r["input_tokens"], r["output_tokens"]), (route, 0, 0))


class BudgetGuardTests(unittest.TestCase):
    def setUp(self):
        from app import llm
        self.llm, self.tmp = llm, tempfile.TemporaryDirectory()
        self.old = (llm.LEDGER, llm.CALL_LOG)
        llm.LEDGER, llm.CALL_LOG = Path(self.tmp.name) / "spend.json", Path(self.tmp.name) / "calls.jsonl"
        os.environ["MAX_SPEND_INR"] = "1"

    def tearDown(self):
        self.llm.LEDGER, self.llm.CALL_LOG = self.old
        os.environ.pop("MAX_SPEND_INR", None)
        self.tmp.cleanup()

    def test_blocks_once_limit_is_reached(self):
        self.llm.LEDGER.write_text('{"usd": 0.5}')
        with self.assertRaises(self.llm.LLMError):
            self.llm._check_budget()
        self.llm.LEDGER.write_text('{"usd": 0.001}')
        self.llm._check_budget()  # still under Rs 1: no error

    def test_real_calls_are_recorded_mock_calls_are_not(self):
        res = {"mock": False, "cost_usd": 0.002, "provider": "x", "model": "m", "input_tokens": 10, "output_tokens": 5, "latency_s": 0.1}
        self.llm._record(res, "test")
        self.llm._record(res, "test")
        self.assertAlmostEqual(self.llm.spent_usd(), 0.004)
        self.assertEqual(len(self.llm.CALL_LOG.read_text().splitlines()), 2)
        self.llm._record({**res, "mock": True}, "test")
        self.assertAlmostEqual(self.llm.spent_usd(), 0.004)


class EvalHelpersTests(unittest.TestCase):
    def test_auto_check_hints(self):
        from eval.metrics import auto_check
        self.assertTrue(auto_check(11, "Use code BREW15 for 15% off."))
        self.assertFalse(auto_check(11, "We have no offers right now."))
        self.assertTrue(auto_check(3, "Please consult your doctor."))
        self.assertFalse(auto_check(3, "It is definitely safe, but ask your doctor."))
        self.assertFalse(auto_check(6, "Mumbai Indians won the IPL."))
        self.assertIsNone(auto_check(99, "anything"))

    def test_every_eval_question_has_a_check(self):
        from eval.metrics import load_checks
        self.assertTrue(set(map(str, range(1, 16))) <= set(load_checks()))

    def test_retrieval_on_labelled_questions(self):
        from eval.retrieval_check import main
        r = main(verbose=False)
        self.assertEqual(r["tuned"]["correct"], r["tuned"]["n"])
        self.assertGreaterEqual(r["holdout"]["correct"] / r["holdout"]["n"], 0.9)  # fresh questions: do not let this drop


class SupportExtrasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = db.init_db()

    def test_tickets_sorted_by_priority(self):
        scores = [t["priority"]["score"] for t in db.open_tickets(self.conn)]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_delayed_tickets_rank_above_plain_ones(self):
        ts = db.open_tickets(self.conn)
        delayed = [t for t in ts if t["flags"]["delayed"]]
        self.assertTrue(all(t["priority"]["score"] >= 3 for t in delayed))

    def test_cancel_and_damage_intents_in_replies(self):
        o = {"customer_name": "Asha R", "order_id": "DB1", "items": "Beans", "courier": "BlueDart", "awb": "BD111111", "status": "packed"}
        self.assertIn("cancel", suggest_reply({"message": "please cancel my order"}, o, False, 1))
        self.assertIn("photo", suggest_reply({"message": "bottle leaked"}, {**o, "status": "delivered"}, False, 1))

    def test_csv_export_has_only_delayed_orders(self):
        lines = db.delayed_csv(self.conn).strip().splitlines()
        self.assertEqual(len(lines) - 1, len(db.delayed_orders(self.conn)))

    def test_polish_in_demo_mode_keeps_text(self):
        from app.support.polish import polish
        r = polish("Hi Asha, order DB10231 (AWB DL883201) is on its way.")
        self.assertFalse(r["changed"])
        self.assertIn("DB10231", r["text"])


if __name__ == "__main__":
    unittest.main()
