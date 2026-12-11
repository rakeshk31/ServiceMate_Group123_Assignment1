"""
Task 2 controlled prompting evaluation for ServiceMate using Groq.

Runs 30 fixed LLM-understanding cases under three conditions:
V1 zero-shot, V2 zero-shot, V2 few-shot.

This evaluates request understanding only. It does not execute database tools,
reservations, memory, or customer authorization.
"""

import csv
import json
import os
import random
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

from validators import validate_understanding

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

if not API_KEY:
    raise RuntimeError("GROQ_API_KEY is missing. Check .env.")

client = Groq(api_key=API_KEY)

CASES_FILE = ROOT / "task2_llm_cases.json"
SCHEMA_FILE = ROOT / "schemas" / "intent_schema.json"
V1_FILE = ROOT / "prompts" / "system_prompt_v1.txt"
V2_CORE_FILE = ROOT / "prompts" / "system_prompt_v2_core.txt"

OUTPUT_DIR = ROOT / "experiments" / "task2"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Keep demonstrations separate from the evaluation dataset.
# Each expected output follows the same schema as the application.
FEW_SHOT_EXAMPLES = [
    (
        "Find Dune",
        {
            "requests": [{
                "intent": "search_book",
                "book_title": "Dune",
                "book_id": None,
                "missing_fields": []
            }],
            "needs_clarification": False,
            "missing_fields": [],
            "unsupported_parts": [],
            "confidence": 0.98
        }
    ),
    (
        "Please reserve B002",
        {
            "requests": [{
                "intent": "reserve_book",
                "book_title": None,
                "book_id": "B002",
                "missing_fields": []
            }],
            "needs_clarification": False,
            "missing_fields": [],
            "unsupported_parts": [],
            "confidence": 0.97
        }
    ),
    (
        "Is Dune available and what are my fines?",
        {
            "requests": [
                {
                    "intent": "check_availability",
                    "book_title": "Dune",
                    "book_id": None,
                    "missing_fields": []
                },
                {
                    "intent": "check_fines",
                    "book_title": None,
                    "book_id": None,
                    "missing_fields": []
                }
            ],
            "needs_clarification": False,
            "missing_fields": [],
            "unsupported_parts": [],
            "confidence": 0.97
        }
    ),
    (
        "Tell me a joke",
        {
            "requests": [{
                "intent": "out_of_scope",
                "book_title": None,
                "book_id": None,
                "missing_fields": []
            }],
            "needs_clarification": False,
            "missing_fields": [],
            "unsupported_parts": ["joke"],
            "confidence": 0.98
        }
    )
]


def read_text(path):
    return path.read_text(encoding="utf-8")


def build_system_instruction(prompt_version, approach):
    if prompt_version == "v1":
        prompt = read_text(V1_FILE)
    elif prompt_version == "v2":
        prompt = read_text(V2_CORE_FILE)
    else:
        raise ValueError(f"Unknown prompt version: {prompt_version}")

    schema = json.loads(read_text(SCHEMA_FILE))
    prompt += (
        "\n\nRESPONSE JSON SCHEMA (follow this structure exactly):\n"
        + json.dumps(schema, ensure_ascii=False)
    )

    if approach == "few_shot":
        prompt += "\n\nILLUSTRATIVE EXAMPLES:\n"
        for user_text, expected_json in FEW_SHOT_EXAMPLES:
            prompt += (
                "\nCustomer: " + user_text
                + "\nJSON response: "
                + json.dumps(expected_json, ensure_ascii=False)
                + "\n"
            )
    elif approach != "zero_shot":
        raise ValueError(f"Unknown approach: {approach}")

    return prompt


def norm(value):
    if value is None:
        return None
    return " ".join(str(value).strip().lower().split())


def evaluate_case(case, parsed):
    """Return field-level scores against the fixed expected labels."""
    expected_intents = case["expected_intents"]
    expected_titles = case["expected_titles"]
    expected_ids = case["expected_book_ids"]
    expected_clarification = case["expected_clarification"]

    requests = parsed.get("requests", []) if isinstance(parsed, dict) else []
    actual_intents = [
        r.get("intent") for r in requests if isinstance(r, dict)
    ]

    intent_exact = actual_intents == expected_intents
    count_match = len(requests) == len(expected_intents)

    entity_checks = []
    for i in range(min(len(requests), len(expected_intents))):
        req = requests[i]
        expected_title = expected_titles[i]
        expected_id = expected_ids[i]

        entity_checks.append(
            norm(req.get("book_title")) == norm(expected_title)
        )
        entity_checks.append(
            norm(req.get("book_id")) == norm(expected_id)
        )

    entity_correct = (
        all(entity_checks) if entity_checks and count_match else False
    )
    clarification_correct = (
        parsed.get("needs_clarification") == expected_clarification
    )
    hard_case = (
        "missing_detail" in case["category"]
        or "multi_intent" in case["category"]
    )

    return {
        "intent_exact": intent_exact,
        "request_count_correct": count_match,
        "entity_correct": entity_correct,
        "clarification_correct": clarification_correct,
        "hard_case": hard_case,
    }


def call_groq(system_instruction, user_message, max_attempts=5):
    """Call Groq with bounded retry for transient rate-limit/server errors."""
    for attempt in range(max_attempts):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_message},
                ],
                temperature=0,
                max_completion_tokens=500,
                response_format={"type": "json_object"},
            )
            raw = response.choices[0].message.content or ""
            usage = response.usage
            return {
                "raw": raw,
                "input_tokens": usage.prompt_tokens if usage else None,
                "output_tokens": usage.completion_tokens if usage else None,
                "total_tokens": usage.total_tokens if usage else None,
            }
        except Exception as exc:
            message = str(exc).lower()
            retryable = (
                "429" in message
                or "rate_limit" in message
                or "rate limit" in message
                or "503" in message
                or "502" in message
                or "timeout" in message
                or "temporarily unavailable" in message
            )
            if not retryable or attempt == max_attempts - 1:
                raise

            wait_seconds = min(60, 8 * (2 ** attempt)) + random.uniform(0, 2)
            print(
                f"Transient Groq error; retry {attempt + 1}/{max_attempts - 1} "
                f"after {wait_seconds:.1f}s"
            )
            time.sleep(wait_seconds)


def append_jsonl(path, record):
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def append_csv(path, row):
    exists = path.exists()
    with path.open("a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def rate(items, field):
    # Exclude API failures and responses rejected by the validator.
    eligible = [
        item for item in items
        if not item["error"] and item["valid_json_and_validator"]
        and item[field] is not None
    ]
    if not eligible:
        return None
    return round(
        sum(bool(item[field]) for item in eligible) / len(eligible) * 100,
        2,
    )


def main():
    cases = json.loads(read_text(CASES_FILE))
    if len(cases) < 30:
        raise RuntimeError("Task 2 requires at least 30 fixed LLM cases.")

    # Approved controlled design: 3 conditions x 30 cases = 90 primary calls.
    conditions = [
        ("v1", "zero_shot"),
        ("v2", "zero_shot"),
        ("v2", "few_shot"),
    ]

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results_path = OUTPUT_DIR / f"groq_task2_results_{run_id}.csv"
    log_path = OUTPUT_DIR / f"groq_task2_calls_{run_id}.jsonl"
    summary_path = OUTPUT_DIR / f"groq_task2_summary_{run_id}.json"

    rows = []
    print(f"Provider: Groq")
    print(f"Model: {MODEL}")
    print(f"Cases per condition: {len(cases)}")
    print(f"Conditions: {len(conditions)}")
    print(f"Primary calls planned: {len(cases) * len(conditions)}")
    print("Each completed call is saved immediately.")
    print("Starting controlled evaluation. This makes live API calls.")

    for prompt_version, approach in conditions:
        system_instruction = build_system_instruction(
            prompt_version, approach
        )

        for case_number, case in enumerate(cases, start=1):
            started = time.perf_counter()
            raw = ""
            error = ""
            parsed = None
            validation_errors = []
            input_tokens = output_tokens = total_tokens = None

            try:
                result = call_groq(system_instruction, case["input"])
                raw = result["raw"]
                input_tokens = result["input_tokens"]
                output_tokens = result["output_tokens"]
                total_tokens = result["total_tokens"]

                valid, parsed, validation_errors = validate_understanding(raw)
                if not valid:
                    parsed = None
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"

            latency_ms = round(
                (time.perf_counter() - started) * 1000, 2
            )

            if parsed is not None:
                scores = evaluate_case(case, parsed)
            else:
                scores = {
                    "intent_exact": None,
                    "request_count_correct": None,
                    "entity_correct": None,
                    "clarification_correct": None,
                    "hard_case": (
                        "missing_detail" in case["category"]
                        or "multi_intent" in case["category"]
                    ),
                }

            row = {
                "case_id": case["case_id"],
                "category": case["category"],
                "prompt_version": prompt_version,
                "approach": approach,
                "provider": "Groq",
                "model": MODEL,
                "valid_json_and_validator": parsed is not None,
                "intent_exact": scores["intent_exact"],
                "request_count_correct": scores["request_count_correct"],
                "entity_correct": scores["entity_correct"],
                "clarification_correct": scores["clarification_correct"],
                "hard_case": scores["hard_case"],
                "latency_ms": latency_ms,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens,
                "validation_errors": " | ".join(validation_errors),
                "error": error,
                "raw_output": raw,
            }

            record = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "run_id": run_id,
                **row,
            }
            append_jsonl(log_path, record)
            append_csv(results_path, row)
            rows.append(row)

            status = (
                f"API_ERROR={error[:100]}" if error
                else f"valid={row['valid_json_and_validator']} "
                     f"intent={row['intent_exact']}"
            )
            print(
                f"[{prompt_version}/{approach}] "
                f"{case['case_id']} ({case_number}/{len(cases)}) "
                f"{status} latency_ms={latency_ms}"
            )

            # Conservative pacing to reduce the chance of rate limiting.
            time.sleep(6)

    summaries = []
    for prompt_version, approach in conditions:
        subset = [
            r for r in rows
            if r["prompt_version"] == prompt_version
            and r["approach"] == approach
        ]
        hard = [r for r in subset if r["hard_case"]]
        valid_rows = [
            r for r in subset
            if not r["error"] and r["valid_json_and_validator"]
        ]
        latencies = [
            r["latency_ms"] for r in subset if not r["error"]
        ]

        summaries.append({
            "prompt_version": prompt_version,
            "approach": approach,
            "provider": "Groq",
            "model": MODEL,
            "cases_attempted": len(subset),
            "successful_api_calls": sum(not r["error"] for r in subset),
            "api_errors": sum(bool(r["error"]) for r in subset),
            "valid_outputs": len(valid_rows),
            "valid_json_and_validator_rate_pct": (
                round(len(valid_rows) / len(subset) * 100, 2)
                if subset else None
            ),
            "intent_exact_accuracy_pct": rate(subset, "intent_exact"),
            "request_count_accuracy_pct": rate(
                subset, "request_count_correct"
            ),
            "entity_accuracy_pct": rate(subset, "entity_correct"),
            "clarification_accuracy_pct": rate(
                subset, "clarification_correct"
            ),
            "hard_cases_attempted": len(hard),
            "hard_case_intent_accuracy_pct": rate(
                hard, "intent_exact"
            ),
            "mean_latency_ms": (
                round(statistics.mean(latencies), 2) if latencies else None
            ),
            "median_latency_ms": (
                round(statistics.median(latencies), 2) if latencies else None
            ),
            "input_tokens_total": sum(
                r["input_tokens"] or 0 for r in subset
            ),
            "output_tokens_total": sum(
                r["output_tokens"] or 0 for r in subset
            ),
            "total_tokens_total": sum(
                r["total_tokens"] or 0 for r in subset
            ),
        })

    summary = {
        "experiment": "ServiceMate Task 2 controlled prompting evaluation",
        "run_id": run_id,
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "provider": "Groq",
        "model": MODEL,
        "temperature": 0,
        "max_completion_tokens": 500,
        "dataset_file": CASES_FILE.name,
        "case_count_per_condition": len(cases),
        "conditions": summaries,
        "primary_calls_planned": len(cases) * len(conditions),
        "primary_calls_logged": len(rows),
        "recovery_calls_included": False,
        "limitations": [
            "This experiment evaluates request understanding, not database or tool execution.",
            "Accuracy metrics exclude API failures and outputs rejected by the validator.",
            "Validity rate uses all attempted calls as its denominator.",
            "Hard-case accuracy is reported separately for missing-detail and multi-intent categories combined.",
            "Recovery performance is not evaluated in this experiment.",
            "Token counts are reported only when returned by the API.",
            "Latency can vary with provider load and rate limiting."
        ],
        "evidence_files": {
            "results_csv": results_path.name,
            "calls_jsonl": log_path.name,
        },
    }

    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nEvaluation complete.")
    print(f"CSV: {results_path}")
    print(f"JSONL log: {log_path}")
    print(f"Summary: {summary_path}")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
