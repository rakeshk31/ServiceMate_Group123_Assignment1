"""End-to-end tests for the provider-independent LLM recovery workflow.

Model responses are mocked deliberately: these tests verify orchestration,
validation, retry limits, and safe failure handling without API charges.
"""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from llm_recovery import understand_with_recovery


def valid_response():
    return json.dumps({
        "requests": [{
            "intent": "search_book",
            "book_title": "The Alchemist",
            "book_id": None,
            "missing_fields": [],
        }],
        "needs_clarification": False,
        "missing_fields": [],
        "unsupported_parts": [],
        "confidence": 0.98,
    })


class TestLLMRecoveryWorkflow(unittest.TestCase):
    def test_valid_first_response_is_accepted_without_retry(self):
        model_call = Mock(return_value=valid_response())

        result = understand_with_recovery("Find The Alchemist", model_call)

        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["attempts"], 1)
        self.assertFalse(result["repaired"])
        self.assertIsNotNone(result["parsed"])
        model_call.assert_called_once()
        self.assertFalse(model_call.call_args.kwargs["repair"])

    def test_invalid_first_response_is_repaired_successfully(self):
        model_call = Mock(side_effect=["{invalid json", valid_response()])

        result = understand_with_recovery("Find The Alchemist", model_call)

        self.assertEqual(result["status"], "recovered")
        self.assertEqual(result["attempts"], 2)
        self.assertTrue(result["repaired"])
        self.assertIsNotNone(result["parsed"])
        self.assertEqual(model_call.call_count, 2)
        self.assertTrue(model_call.call_args.kwargs["repair"])
        self.assertIn("Return only corrected JSON", model_call.call_args.args[0])

    def test_second_invalid_response_fails_safely(self):
        model_call = Mock(side_effect=["{invalid json", "still not json"])

        result = understand_with_recovery("Find The Alchemist", model_call)

        self.assertEqual(result["status"], "clarification_required")
        self.assertEqual(result["attempts"], 2)
        self.assertIsNone(result["parsed"])
        self.assertEqual(result["recovery"]["action"], "clarify")
        self.assertEqual(model_call.call_count, 2)  # no unbounded retry loop

    def test_provider_exception_is_not_misreported_as_validation_failure(self):
        model_call = Mock(side_effect=TimeoutError("provider timeout"))

        with self.assertRaises(TimeoutError):
            understand_with_recovery("Find The Alchemist", model_call)

        model_call.assert_called_once()


if __name__ == "__main__":
    unittest.main()
