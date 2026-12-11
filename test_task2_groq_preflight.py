
import json

from groq_eval_client import MODEL_A, MODEL_B
from task2_prompt_eval import (
    build_system_instruction,
    call_groq,
    evaluate_case,
    CONDITIONS,
)
from validators import validate_understanding

MODELS = [MODEL_A, MODEL_B]

TEST_CASES = [
    {
        "case_id": "P01",
        "input": "Find Dune",
        "expected_intents": ["search_book"],
        "expected_titles": ["Dune"],
        "expected_book_ids": [None],
        "expected_clarification": False,
        "category": "simple"
    },
    {
        "case_id": "P02",
        "input": "Reserve a book",
        "expected_intents": ["reserve_book"],
        "expected_titles": [None],
        "expected_book_ids": [None],
        "expected_clarification": True,
        "category": "missing_detail"
    },
    {
        "case_id": "P03",
        "input": "Is Dune available and what are my fines?",
        "expected_intents": [
            "check_availability",
            "check_fines"
        ],
        "expected_titles": ["Dune", None],
        "expected_book_ids": [None, None],
        "expected_clarification": False,
        "category": "multi_intent"
    }
]

# Verify that all prompt conditions can be constructed.
for prompt_version, approach in CONDITIONS:
    instruction = build_system_instruction(
        prompt_version,
        approach
    )
    assert instruction.strip()
    print(f"Prompt construction OK: {prompt_version}/{approach}")

print("\nStarting six controlled API calls...\n")

results = []

for model in MODELS:

    for case in TEST_CASES:

        # Use the V2 few-shot condition for this integration test.
        instruction = build_system_instruction("v2", "few_shot")

        print("=" * 60)
        print("Model:", model)
        print("Case:", case["case_id"])
        print("Input:", case["input"])

        try:
            response = call_groq(
                model,
                instruction,
                case["input"]
            )

            raw = response["raw_output"]

            valid, parsed, errors = validate_understanding(raw)

            if valid:
                scores = evaluate_case(case, parsed)
                print("Schema validation: PASS")
                print("Intent exact:", scores["intent_exact"])
                print("Entity correct:", scores["entity_correct"])
                print("Clarification correct:",
                      scores["clarification_correct"])
            else:
                scores = None
                print("Schema validation: FAIL")
                print("Errors:", errors)

            results.append({
                "model": model,
                "case_id": case["case_id"],
                "valid": valid,
                "scores": scores,
                "validation_errors": errors,
                "raw_output": raw
            })

        except Exception as exc:
            print("API ERROR:", type(exc).__name__, str(exc))

print("\n" + "=" * 60)
print("PREFLIGHT SUMMARY")

for result in results:
    print(
        result["model"],
        result["case_id"],
        "VALID" if result["valid"] else "INVALID"
    )

print(
    "\nSuccessful validated responses:",
    sum(r["valid"] for r in results),
    "out of",
    len(results)
)

with open(
    "task2_preflight_results.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(results, file, indent=2, ensure_ascii=False)

print("Evidence saved: task2_preflight_results.json")
