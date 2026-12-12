import io
import json
import unittest
from contextlib import redirect_stdout

from src.cli import main
from src.cooldown import evaluate_cooldown, summarize_attempts


class EvaluateCooldownTests(unittest.TestCase):
    def test_cooling_down(self):
        result = evaluate_cooldown(
            "2026-03-01T00:00:00Z", "2026-03-01T06:00:00Z"
        )
        self.assertEqual(result["status"], "cooling_down")
        self.assertEqual(result["earliest_retry_at"], "2026-03-02T00:00:00+00:00")
        self.assertEqual(result["hours_remaining"], 18.0)
        self.assertFalse(result["retry_allowed"])
        self.assertEqual(result["intermediate_state"], "unverified")
        self.assertEqual(
            result["checklist"],
            [
                "do not retry yet",
                "prepare a plain connection without proxy or VPN for the retry",
                "unknown whether an early retry resets the timer; assume it might",
            ],
        )

    def test_ready_exactly_at_boundary(self):
        result = evaluate_cooldown(
            "2026-03-01T10:00:00Z", "2026-03-02T10:00:00Z"
        )
        self.assertEqual(result["status"], "ready_to_retry")
        self.assertEqual(result["hours_remaining"], 0.0)
        self.assertTrue(result["retry_allowed"])
        self.assertEqual(
            result["checklist"],
            [
                "disable proxy or VPN",
                "use a plain residential or mobile connection",
                "retry the same account instead of registering a duplicate",
                "finish provisioning after login",
            ],
        )

    def test_complete_takes_precedence(self):
        result = evaluate_cooldown(
            "2026-03-01T00:00:00Z",
            "2026-03-01T01:00:00Z",
            provisioning_complete=True,
        )
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["hours_remaining"], 0.0)
        self.assertFalse(result["retry_allowed"])
        self.assertEqual(result["intermediate_state"], "provisioned")
        self.assertEqual(result["checklist"], [])

    def test_verified_not_provisioned_state(self):
        result = evaluate_cooldown(
            "2026-03-01T00:00:00Z",
            "2026-03-01T01:00:00Z",
            email_verified=True,
        )
        self.assertEqual(result["intermediate_state"], "verified_not_provisioned")
        self.assertEqual(result["status"], "cooling_down")

    def test_unverified_state(self):
        result = evaluate_cooldown(
            "2026-03-01T00:00:00Z", "2026-03-01T01:00:00Z"
        )
        self.assertEqual(result["intermediate_state"], "unverified")

    def test_reset_wording_unknown(self):
        result = evaluate_cooldown(
            "2026-03-01T00:00:00Z",
            "2026-03-01T01:00:00Z",
            retry_resets_cooldown=None,
        )
        self.assertIn(
            "unknown whether an early retry resets the timer; assume it might",
            result["checklist"],
        )

    def test_reset_wording_true(self):
        result = evaluate_cooldown(
            "2026-03-01T00:00:00Z",
            "2026-03-01T01:00:00Z",
            retry_resets_cooldown=True,
        )
        self.assertIn("an early retry resets the cooldown timer", result["checklist"])

    def test_reset_wording_false(self):
        result = evaluate_cooldown(
            "2026-03-01T00:00:00Z",
            "2026-03-01T01:00:00Z",
            retry_resets_cooldown=False,
        )
        self.assertIn(
            "an early retry does not reset the cooldown timer", result["checklist"]
        )

    def test_invalid_cooldown_raises(self):
        for hours in (0, -1, -24.5):
            with self.assertRaises(ValueError):
                evaluate_cooldown(
                    "2026-03-01T00:00:00Z",
                    "2026-03-01T01:00:00Z",
                    cooldown_hours=hours,
                )

    def test_now_before_blocked_raises(self):
        with self.assertRaises(ValueError):
            evaluate_cooldown(
                "2026-03-02T00:00:00Z", "2026-03-01T23:59:59Z"
            )

    def test_unparseable_timestamp_raises(self):
        with self.assertRaises(ValueError):
            evaluate_cooldown("not-a-time", "2026-03-01T01:00:00Z")


class SummarizeAttemptsTests(unittest.TestCase):
    def test_counts(self):
        result = summarize_attempts([
            {"outcome": "blocked"}, {"outcome": "blocked"},
            {"outcome": "ready"}, {"outcome": "succeeded"},
        ])
        self.assertEqual(result, {"count": 4, "blocked_count": 2,
                                  "success_count": 1, "last_outcome": "succeeded"})

    def test_empty(self):
        self.assertEqual(summarize_attempts([]),
                         {"count": 0, "blocked_count": 0,
                          "success_count": 0, "last_outcome": None})

    def test_unknown_outcome_raises(self):
        with self.assertRaises(ValueError):
            summarize_attempts([{"outcome": "vanished"}])


class CliTests(unittest.TestCase):
    def _run(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(argv)
        return code, json.loads(buf.getvalue())

    def test_cli_ready_exit_zero(self):
        code, payload = self._run(["--blocked-at", "2026-01-01T09:00:00+00:00",
                                   "--now", "2026-01-02T10:00:00+00:00",
                                   "--email-verified"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "ready_to_retry")

    def test_cli_cooling_exit_one(self):
        code, payload = self._run(["--blocked-at", "2026-01-01T09:00:00+00:00",
                                   "--now", "2026-01-01T20:00:00+00:00"])
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "cooling_down")
        self.assertEqual(payload["hours_remaining"], 13.0)


if __name__ == "__main__":
    unittest.main()
