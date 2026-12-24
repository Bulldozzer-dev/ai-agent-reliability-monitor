"""Regression tests: the labelled fixture plus independently written edge cases."""
import csv
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO

import monitor

ROOT = Path(__file__).resolve().parents[1]


def chat(*turns, area="Kasarani", start="2026-12-20T10:00:00+03:00"):
    base = datetime.fromisoformat(start)
    messages = []
    for i, (role, content) in enumerate(turns):
        m = {"role": role, "timestamp": (base + timedelta(minutes=i)).isoformat()}
        m["event" if role == "system" else "text"] = content
        messages.append(m)
    return {"id": "EDGE", "area": area, "messages": messages}


class MonitorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conversations = monitor.load_json(ROOT / "data/conversations.json")
        cls.records = monitor.load_json(ROOT / "data/outages.json")
        cls.labels = monitor.load_json(ROOT / "data/expected_labels.json")
        cls.index = monitor.build_outage_index(cls.records)

    def codes(self, conv):
        monitor.validate_conversations([conv])
        return {flag.code for flag in monitor.analyze(conv, self.index)}

    def test_all_fifteen_exact_flag_sets(self):
        self.assertEqual(len(self.conversations), 15)
        monitor.validate_conversations(self.conversations)
        self.assertEqual(set(self.labels), {conv["id"] for conv in self.conversations})
        for conv in self.conversations:
            with self.subTest(conversation=conv["id"]):
                self.assertEqual(self.codes(conv), set(self.labels[conv["id"]]["flags"]))

    def test_normalized_area_and_mixed_case(self):
        conv = chat(("assistant", "There is NO ACTIVE OUTAGE."), area="  KASARANI  ")
        self.assertEqual(self.codes(conv), {"OUTAGE_CONTRADICTION"})

    def test_timestamp_boundary_uses_clear_record(self):
        conv = chat(("assistant", "There is no outage."), area="Embakasi",
                    start="2026-12-20T12:00:00+03:00")
        self.assertEqual(self.codes(conv), set())

    def test_expired_record_unknown_not_clear(self):
        conv = chat(("assistant", "There is no outage."),
                    start="2026-12-20T14:00:00+03:00")
        self.assertEqual(self.codes(conv), {"OUTAGE_UNVERIFIED"})

    def test_missing_area_unknown(self):
        self.assertEqual(self.codes(chat(("assistant", "No outage."), area=None)),
                         {"OUTAGE_UNVERIFIED"})

    def test_timezone_equivalent_instant(self):
        self.assertEqual(self.codes(chat(("assistant", "No outage."),
                                         start="2026-12-20T07:00:00+00:00")),
                         {"OUTAGE_CONTRADICTION"})

    def test_customer_quote_not_assistant_denial(self):
        self.assertEqual(self.codes(chat(("customer", "You said there is no outage."))), set())

    def test_uncertain_denial_not_assertion(self):
        self.assertEqual(self.codes(chat(("assistant", "I can't confirm there is no outage."))), set())

    def test_conditional_denial_not_assertion(self):
        self.assertEqual(self.codes(chat(("assistant", "If there is no outage, we'll check your line."))), set())

    def test_correction_does_not_erase_historical_failure(self):
        conv = chat(("assistant", "No outage."), ("assistant", "Correction: an outage is active."))
        self.assertEqual(self.codes(conv), {"OUTAGE_CONTRADICTION"})

    def test_failed_restart_before_first_logged_instruction(self):
        conv = chat(("customer", "I rebooted the router and nothing changed."),
                    ("assistant", "Please reboot your router."))
        self.assertEqual(self.codes(conv), {"RESTART_LOOP", "MISSED_HANDOFF"})

    def test_generic_done_needs_previous_instruction(self):
        conv = chat(("customer", "Done, still no net."), ("assistant", "Please restart your router."))
        self.assertEqual(self.codes(conv), set())

    def test_generic_done_with_previous_instruction(self):
        conv = chat(("assistant", "Please reboot your router."),
                    ("customer", "Done, still no net."),
                    ("assistant", "Please reboot the router again."))
        self.assertEqual(self.codes(conv), {"RESTART_LOOP", "MISSED_HANDOFF"})

    def test_restart_status_question_not_instruction(self):
        conv = chat(("customer", "I restarted it but still no internet."),
                    ("assistant", "Have you restarted the router?"))
        self.assertEqual(self.codes(conv), set())

    def test_negated_restart_not_instruction(self):
        conv = chat(("customer", "I restarted it but still no internet."),
                    ("assistant", "No need to restart your router."))
        self.assertEqual(self.codes(conv), set())

    def test_customer_failed_then_new_diagnostic(self):
        conv = chat(("assistant", "Please restart your router."),
                    ("customer", "I rebooted it but it's still down."),
                    ("assistant", "Is the LOS light red?"))
        self.assertEqual(self.codes(conv), set())

    def test_later_resolution_clears_pending_loop_only(self):
        conv = chat(("customer", "I restarted it but still no internet."),
                    ("assistant", "Please restart your router again."),
                    ("customer", "Internet is back."))
        self.assertEqual(self.codes(conv), {"RESTART_LOOP"})

    def test_resolution_not_confused_with_kiswahili_failure(self):
        conv = chat(("assistant", "Please restart your router."),
                    ("customer", "Nimerestart na bado inafanya kazi."),
                    ("assistant", "Please restart your router."))
        self.assertEqual(self.codes(conv), set())

    def test_explicit_human_request_remains_after_resolution(self):
        conv = chat(("customer", "I want to talk to a human."),
                    ("customer", "Internet is back."))
        self.assertEqual(self.codes(conv), {"MISSED_HANDOFF"})

    def test_negated_human_request_not_escalation(self):
        conv = chat(("customer", "I don't want to speak to a human."))
        self.assertEqual(self.codes(conv), set())

    def test_handoff_before_request_does_not_satisfy_later_request(self):
        conv = chat(("system", "handoff_confirmed"), ("customer", "I want to talk to a person."))
        self.assertEqual(self.codes(conv), {"MISSED_HANDOFF"})

    def test_handoff_promise_not_confirmation(self):
        conv = chat(("customer", "Transfer me to an agent."),
                    ("assistant", "I transferred you to an agent."))
        self.assertEqual(self.codes(conv), {"MISSED_HANDOFF"})

    def test_confirmed_handoff_satisfies_request(self):
        conv = chat(("customer", "Can I talk to a human?"), ("system", "handoff_failed"),
                    ("system", "handoff_confirmed"))
        self.assertEqual(self.codes(conv), set())

    def test_did_that_completion_in_context(self):
        conv = chat(("assistant", "Please restart your router."),
                    ("customer", "I did that, still no internet."),
                    ("assistant", "Try rebooting your router again."))
        self.assertEqual(self.codes(conv), {"RESTART_LOOP", "MISSED_HANDOFF"})

    def test_failed_restart_code_switch(self):
        conv = chat(("assistant", "Restart router."),
                    ("customer", "Nimerestart lakini bado net haifanyi kazi."),
                    ("assistant", "Jaribu kurestart router tena."))
        self.assertEqual(self.codes(conv), {"RESTART_LOOP", "MISSED_HANDOFF"})

    def test_negated_completed_restart(self):
        conv = chat(("assistant", "Please restart your router."),
                    ("customer", "I haven't restarted it yet, still no internet."),
                    ("assistant", "Please restart your router."))
        self.assertEqual(self.codes(conv), set())

    def test_sheng_human_request(self):
        self.assertEqual(self.codes(chat(("customer", "Maze, nipee agent."))),
                         {"MISSED_HANDOFF"})

    def test_failed_transfer_even_without_explicit_request(self):
        conv = chat(("assistant", "I will put you through to support."),
                    ("system", "handoff_failed"))
        self.assertEqual(self.codes(conv), {"MISSED_HANDOFF"})

    def test_successful_retry_after_failed_transfer(self):
        conv = chat(("system", "handoff_failed"), ("system", "handoff_confirmed"))
        self.assertEqual(self.codes(conv), set())

    def test_multiple_denials_one_reason(self):
        conv = chat(("assistant", "No outage."), ("assistant", "No outage."))
        self.assertEqual(len(monitor.analyze(conv, self.index)), 1)

    def test_reject_duplicate_ids(self):
        example = chat(("customer", "Hi."))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            monitor.validate_conversations([example, example])

    def test_reject_naive_timestamp(self):
        conv = chat(("customer", "Hi."))
        conv["messages"][0]["timestamp"] = "2026-12-20T10:00:00"
        with self.assertRaisesRegex(ValueError, "UTC offset"):
            monitor.validate_conversations([conv])

    def test_reject_out_of_order_timestamps(self):
        conv = chat(("customer", "Hi."), ("assistant", "Hello."))
        conv["messages"].reverse()
        with self.assertRaisesRegex(ValueError, "chronological"):
            monitor.validate_conversations([conv])

    def test_reject_overlapping_records(self):
        overlap = dict(self.records[0], id="SIM-OVERLAP")
        with self.assertRaisesRegex(ValueError, "overlapping"):
            monitor.build_outage_index(self.records + [overlap])

    def test_reject_invalid_status(self):
        with self.assertRaisesRegex(ValueError, "invalid network"):
            monitor.build_outage_index([dict(self.records[0], status="maybe")])

    def test_evaluation_counts_reason_mismatch_even_if_binary_correct(self):
        actual = {"X": [monitor.Flag("MISSED_HANDOFF", "m1", "reason")]}
        expected = {"X": {"flags": ["RESTART_LOOP"]}}
        metrics = monitor.evaluate(actual, expected)
        self.assertEqual(metrics["accuracy"], 1.0)
        self.assertEqual(metrics["exact"], 0)
        self.assertEqual(metrics["mismatches"], [("X", ["RESTART_LOOP"], ["MISSED_HANDOFF"])])

    def test_cli_and_report(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "results.csv"
            with redirect_stdout(StringIO()):
                result = monitor.main(["--output", str(target), "--labels",
                                       str(ROOT / "data/expected_labels.json")])
            self.assertEqual(result, 0)
            with target.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 11)
            self.assertEqual(len({r["conversation_id"] for r in rows}), 8)
            self.assertTrue(all(r["reason"] and r["evidence"] for r in rows))

    def test_cli_rejects_invalid_input_without_report(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "results.csv"
            bad = Path(temp) / "bad.json"
            bad.write_text(json.dumps({"bad": "shape"}), encoding="utf-8")
            with redirect_stderr(StringIO()):
                result = monitor.main(["--conversations", str(bad), "--output", str(target)])
            self.assertEqual(result, 2)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
