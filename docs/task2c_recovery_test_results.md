# Task 2(c) — Structured-output validation and recovery evidence

## Implementation

- `validators.py` parses and validates model output against the ServiceMate response contract.
- `llm_recovery.py` implements provider-independent orchestration: validate the first response, allow exactly one repair call when invalid, validate the repaired response, and return a safe clarification outcome if it remains invalid.
- `llm_handler.py` connects the Gemini adapter to this shared recovery workflow.
- Provider/API exceptions propagate to the caller and are not misclassified as schema-validation failures.

## Automated test evidence

Command: `python -m pytest -q tests`

Result: **39 passed**.

The four dedicated workflow tests in `tests/test_llm_recovery.py` cover:

| Scenario | Expected behavior | Test result |
|---|---|---|
| Initial model response is valid | Accept on first attempt; no repair call | Passed |
| Initial response is invalid; repair is valid | Accept repaired response after one retry | Passed |
| Initial and repaired responses are invalid | Stop after one retry and request clarification | Passed |
| Provider call raises an exception | Propagate provider failure; do not label it a validation failure | Passed |

The existing `tests/test_validators.py` contributes six additional validator and recovery-policy tests.

## Interpretation and limitations

These are deterministic, mocked tests of the application recovery workflow. They verify control flow and safety behavior without making live model/API calls. They do **not** measure a real LLM's probability of producing a repairable response, and they must not be presented as live-model recovery performance. The primary 180-call Groq experiment did not include recovery calls; its results remain separate.

For a live recovery-rate experiment, record each original invalid response, repair prompt/call, repaired response, validation result, model, latency, and token usage in a separate experiment log. Report recovery success as successfully validated repairs divided by attempted repairs, and separately report safe rejections.
