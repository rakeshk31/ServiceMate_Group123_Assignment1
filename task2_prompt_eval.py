"""
ServiceMate Task 2: controlled prompt evaluation using two Groq models.

Design:
  Models: openai/gpt-oss-20b, qwen/qwen3.8-27b
  Conditions:
    E1: V1 zero-shot
    E2: V2 zero-shot
    E3: V2 few-shot

The JSONL file is the source of truth. Each completed attempt is appended
immediately. Set TASK2_RUN_ID in .env to resume the same run after interruption.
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
if not API_KEY:
    raise RuntimeError("GROQ_API_KEY is missing. Check your .env file.")

MODELS = [
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
]

CONDITIONS = [
    ("v1", "zero_shot"),
    ("v2", "zero_shot"),
    ("v2", "few_shot"),
]

CASES_FILE = ROOT / "task2_llm_cases.json"
V1_FILE = ROOT / "prompts" / "system_prompt_v1.txt"
V2_CORE_FILE = ROOT / "prompts" / "system_prompt_v2_core.txt"

OUTPUT_DIR = ROOT / "experiments" / "task2"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MAX_COMPLETION_TOKENS = int(os.getenv("TASK2_MAX_COMPLETION_TOKENS", "1200"))
PAUSE_SECONDS = float(os.getenv("TASK2_PAUSE_SECONDS", "6"))
MAX_API_ATTEMPTS = 3

client = Groq(api_key=API_KEY)


# Demonstrations are separate from the 30 evaluation cases.
# All examples use the ServiceMate output contract.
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


OUTPUT_CONTRACT = """
OUTPUT CONTRACT — FOLLOW EXACTLY

Return exactly one JSON object. Do not return Markdown, explanations,
schema metadata, or text before or after the JSON.

The root object must contain exactly these keys:
- requests
- needs_clarification
- missing_fields
- unsupported_parts
- confidence

Each object in requests must contain exactly these keys:
- intent
- book_title
- book_id
- missing_fields

Allowed intent values:
search_book, check_availability, reserve_book, check_fines, out_of_scope.

Use null for an unknown book_title or book_id.
Use [] for an empty array.
Use JSON true or false for needs_clarification.
Use a number from 0 to 1 for confidence.
Do not add keys such as $schema, title, properties, customer_id,
reservation_id, confirmed, or explanations.
Preserve the order of multiple requests in the customer's message.
"""


def read_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(
            f"Required prompt file not found: {path}\n"
            "Check that system_prompt_v1.txt and "
            "system_prompt_v2_core.txt exist in the prompts folder."
        )
    return path.read_text(encoding="utf-8")


def build_system_instruction(prompt_version: str, approach: str) -> str:
    if prompt_version == "v1":
        prompt = read_text(V1_FILE)
    elif prompt_version == "v2":
        prompt = read_text(V2_CORE_FILE)
    else:
        raise ValueError(f"Unknown prompt version: {prompt_version}")

    # Deliberately do not append the full JSON Schema.
    # The compact output contract plus Python validator define the contract.
    prompt = prompt.rstrip() + "\n\n" + OUTPUT_CONTRACT

    if approach == "few_shot":
        prompt += "\n\nILLUSTRATIVE EXAMPLES\n"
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


def evaluate_case(case: dict, parsed: dict) -> dict:
    """Score a validator-approved response against fixed gold labels."""
    expected_intents = case["expected_intents"]
    expected_titles = case["expected_titles"]
    expected_ids = case["expected_book_ids"]
    expected_clarification = case["expected_clarification"]

    requests = parsed.get("requests", [])
    actual_intents = [r.get("intent") for r in requests]

    count_match = len(requests) == len(expected_intents)
    intent_exact = actual_intents == expected_intents

    # Score title and ID slots, including expected null values.
    # A wrong request count is an entity failure.
    entity_checks = []
    if count_match:
        for index, req in enumerate(requests):
            entity_checks.append(
                norm(req.get("book_title")) == norm(expected_titles[index])
            )
            entity_checks.append(
                norm(req.get("book_id")) == norm(expected_ids[index])
            )
        entity_correct = all(entity_checks)
    else:
        entity_correct = False

    clarification_correct = (
        parsed.get("needs_clarification") == expected_clarification
    )

    category = case["category"]
    hard_case = (
        "missing_detail" in category or "multi_intent" in category
    )

    return {
        "intent_exact": intent_exact,
        "request_count_correct": count_match,
        "entity_correct": entity_correct,
        "clarification_correct": clarification_correct,
        "hard_case": hard_case,
    }


def call_groq(model: str, system_instruction: str, user_message: str) -> dict:
    """Call Groq with bounded retries for transient failures."""
    for attempt in range(1, MAX_API_ATTEMPTS + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_message},
                ],
                temperature=0,
                max_completion_tokens=MAX_COMPLETION_TOKENS,
                response_format={"type": "json_object"},
            )

            raw = response.choices[0].message.content or ""
            usage = response.usage

            return {
                "raw_output": raw,
                "input_tokens": usage.prompt_tokens if usage else None,
                "output_tokens": usage.completion_tokens if usage else None,
                "total_tokens": usage.total_tokens if usage else None,
            }

        except Exception as exc:
            message = str(exc).lower()
            retryable = any(
                marker in message
                for marker in (
                    "429", "rate_limit", "rate limit",
                    "502", "503", "504", "timeout",
                    "temporarily unavailable",
                )
            )

            if not retryable or attempt == MAX_API_ATTEMPTS:
                raise

            wait_seconds = min(60, 10 * (2 ** (attempt - 1)))
            print(
                f"Transient error for {model}; "
                f"retrying in {wait_seconds}s "
                f"({attempt}/{MAX_API_ATTEMPTS - 1})"
            )
            time.sleep(wait_seconds)

    raise RuntimeError("Groq call ended without a response.")


def classify_failure(api_error: str, validation_errors: list) -> str:
    if api_error:
        return "api_error"
    if any(str(error).startswith("invalid_json:") for error in validation_errors):
        return "json_parse_error"
    if validation_errors:
        return "schema_or_business_validation_error"
    return "success"


def append_jsonl(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")
        file.flush()
        os.fsync(file.fileno())


def load_existing_records(path: Path) -> list:
    if not path.exists():
        return []

    records = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"Warning: ignoring malformed JSONL line {line_number}")
    return records


def write_csv(path: Path, records: list) -> None:
    if not records:
        return
    fieldnames = list(records[0].keys())
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def metric_rate(records: list, field: str, valid_only: bool = True):
    eligible = [
        row for row in records
        if row.get(field) is not None
        and (not valid_only or row.get("status") == "success")
    ]
    if not eligible:
        return None
    return round(
        sum(bool(row[field]) for row in eligible) / len(eligible) * 100,
        2,
    )


def summarize_condition(records: list, model: str,
                        prompt_version: str, approach: str) -> dict:
    subset = [
        row for row in records
        if row["model"] == model
        and row["prompt_version"] == prompt_version
        and row["approach"] == approach
    ]

    successful = [row for row in subset if row["status"] == "success"]
    hard = [row for row in subset if row["hard_case"]]
    non_api_latencies = [
        row["latency_ms"] for row in subset
        if row["status"] != "api_error"
    ]

    def all_attempt_rate(field):
        eligible = [row for row in subset if row["status"] != "api_error"]
        if not eligible:
            return None
        return round(
            sum(
                row["status"] == "success" and bool(row[field])
                for row in eligible
            ) / len(eligible) * 100,
            2,
        )

    return {
        "model": model,
        "prompt_version": prompt_version,
        "approach": approach,
        "cases_attempted": len(subset),
        "successful_api_calls": sum(
            row["status"] != "api_error" for row in subset
        ),
        "api_errors": sum(row["status"] == "api_error" for row in subset),
        "json_parse_errors": sum(
            row["status"] == "json_parse_error" for row in subset
        ),
        "validation_errors": sum(
            row["status"] == "schema_or_business_validation_error"
            for row in subset
        ),
        "valid_outputs": len(successful),
        "valid_output_rate_pct": (
            round(len(successful) / len(subset) * 100, 2)
            if subset else None
        ),
        "intent_accuracy_valid_outputs_pct": metric_rate(
            subset, "intent_exact", valid_only=True
        ),
        "intent_accuracy_non_api_attempts_pct": all_attempt_rate(
            "intent_exact"
        ),
        "request_count_accuracy_valid_outputs_pct": metric_rate(
            subset, "request_count_correct", valid_only=True
        ),
        "entity_accuracy_valid_outputs_pct": metric_rate(
            subset, "entity_correct", valid_only=True
        ),
        "clarification_accuracy_valid_outputs_pct": metric_rate(
            subset, "clarification_correct", valid_only=True
        ),
        "hard_cases_attempted": len(hard),
        "hard_case_intent_accuracy_valid_outputs_pct": metric_rate(
            hard, "intent_exact", valid_only=True
        ),
        "mean_latency_ms": (
            round(statistics.mean(non_api_latencies), 2)
            if non_api_latencies else None
        ),
        "median_latency_ms": (
            round(statistics.median(non_api_latencies), 2)
            if non_api_latencies else None
        ),
        "input_tokens_total": sum(row["input_tokens"] or 0 for row in subset),
        "output_tokens_total": sum(row["output_tokens"] or 0 for row in subset),
        "total_tokens_total": sum(row["total_tokens"] or 0 for row in subset),
    }


def main():
    if not CASES_FILE.exists():
        raise FileNotFoundError(f"Test case file not found: {CASES_FILE}")

    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    if len(cases) < 30:
        raise RuntimeError(
            f"Task 2 requires at least 30 cases; found {len(cases)}."
        )

    # Use an explicit run ID to resume. Otherwise create a fresh run.
    run_id = os.getenv("TASK2_RUN_ID", "").strip()
    if not run_id:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    log_path = OUTPUT_DIR / f"groq_task2_calls_{run_id}.jsonl"
    csv_path = OUTPUT_DIR / f"groq_task2_results_{run_id}.csv"
    summary_path = OUTPUT_DIR / f"groq_task2_summary_{run_id}.json"

    records = load_existing_records(log_path)
    completed = {
        (
            row["model"],
            row["prompt_version"],
            row["approach"],
            row["case_id"],
        )
        for row in records
    }

    # Rebuild CSV from the JSONL source of truth on startup.
    write_csv(csv_path, records)

    total_planned = len(MODELS) * len(CONDITIONS) * len(cases)
    print("Provider: Groq")
    print("Models:", ", ".join(MODELS))
    print("Prompt conditions:", len(CONDITIONS))
    print("Cases per condition/model:", len(cases))
    print("Primary attempts planned:", total_planned)
    print("Already completed for this run:", len(completed))
    print("Run ID:", run_id)
    print("Results are persisted after every attempt.")

    for model in MODELS:
        for prompt_version, approach in CONDITIONS:
            system_instruction = build_system_instruction(
                prompt_version, approach
            )

            for case_index, case in enumerate(cases, start=1):
                key = (
                    model,
                    prompt_version,
                    approach,
                    case["case_id"],
                )
                if key in completed:
                    print(
                        f"SKIP already logged: {model} "
                        f"{prompt_version}/{approach} {case['case_id']}"
                    )
                    continue

                started = time.perf_counter()
                raw_output = ""
                api_error = ""
                validation_errors = []
                parsed = None
                input_tokens = output_tokens = total_tokens = None

                try:
                    result = call_groq(
                        model,
                        system_instruction,
                        case["input"],
                    )
                    raw_output = result["raw_output"]
                    input_tokens = result["input_tokens"]
                    output_tokens = result["output_tokens"]
                    total_tokens = result["total_tokens"]

                    valid, parsed, validation_errors = validate_understanding(
                        raw_output
                    )
                    if not valid:
                        parsed = None

                except Exception as exc:
                    api_error = f"{type(exc).__name__}: {exc}"

                latency_ms = round(
                    (time.perf_counter() - started) * 1000, 2
                )
                status = classify_failure(api_error, validation_errors)

                if parsed is not None:
                    scores = evaluate_case(case, parsed)
                else:
                    category = case["category"]
                    scores = {
                        "intent_exact": None,
                        "request_count_correct": None,
                        "entity_correct": None,
                        "clarification_correct": None,
                        "hard_case": (
                            "missing_detail" in category
                            or "multi_intent" in category
                        ),
                    }

                record = {
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "run_id": run_id,
                    "case_id": case["case_id"],
                    "category": case["category"],
                    "input": case["input"],
                    "prompt_version": prompt_version,
                    "approach": approach,
                    "provider": "Groq",
                    "model": model,
                    "status": status,
                    "valid_json_and_validator": parsed is not None,
                    **scores,
                    "latency_ms": latency_ms,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "total_tokens": total_tokens,
                    "validation_errors": " | ".join(validation_errors),
                    "error": api_error,
                    "raw_output": raw_output,
                }

                append_jsonl(log_path, record)
                records.append(record)
                completed.add(key)
                write_csv(csv_path, records)

                print(
                    f"[{model} | {prompt_version}/{approach}] "
                    f"{case['case_id']} ({case_index}/{len(cases)}) "
                    f"status={status} "
                    f"intent={record['intent_exact']} "
                    f"latency_ms={latency_ms}"
                )

                if PAUSE_SECONDS > 0:
                    time.sleep(PAUSE_SECONDS)

    summaries = []
    for model in MODELS:
        for prompt_version, approach in CONDITIONS:
            summaries.append(
                summarize_condition(
                    records, model, prompt_version, approach
                )
            )

    summary = {
        "experiment": "ServiceMate Task 2 controlled prompting evaluation",
        "run_id": run_id,
        "run_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "provider": "Groq",
        "models": MODELS,
        "temperature": 0,
        "max_completion_tokens": MAX_COMPLETION_TOKENS,
        "pause_seconds_between_attempts": PAUSE_SECONDS,
        "dataset_file": CASES_FILE.name,
        "case_count": len(cases),
        "conditions": summaries,
        "primary_calls_planned": total_planned,
        "primary_calls_logged_for_run": len(records),
        "recovery_calls_included": False,
        "limitations": [
            "This experiment evaluates request understanding, not database or tool execution.",
            "Prompt accuracy on valid outputs excludes API, JSON parsing and validation failures.",
            "Non-API-attempt intent accuracy treats invalid outputs as unsuccessful.",
            "Validity rate uses all attempted calls as its denominator.",
            "Hard-case accuracy combines missing-detail and multi-intent cases.",
            "The same fixed test cases and prompt conditions are used for both models.",
            "Latency can vary with provider load and network conditions."
        ],
        "evidence_files": {
            "results_csv": csv_path.name,
            "calls_jsonl": log_path.name,
        },
    }

    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nEvaluation run complete.")
    print("CSV:", csv_path)
    print("JSONL:", log_path)
    print("Summary:", summary_path)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
