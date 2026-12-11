
import json
from pathlib import Path

from groq_eval_client import (
    generate_json,
    MODEL_A,
    MODEL_B
)

from validators import validate_understanding

ROOT = Path(__file__).resolve().parent

schema = json.loads(
    (ROOT / "schemas" / "intent_schema.json").read_text(
        encoding="utf-8"
    )
)

system_prompt = """
You are the request-understanding component of ServiceMate,
a library assistant.

Identify the customer's request and return exactly one JSON object.

The root object must contain only:
requests, needs_clarification, missing_fields,
unsupported_parts, confidence.

Each request must contain only:
intent, book_title, book_id, missing_fields.

Allowed intents:
search_book, check_availability, reserve_book,
check_fines, out_of_scope.

Use null when book_title or book_id is unknown.
Use an empty list when there are no missing fields.
Use a JSON boolean for needs_clarification.
Use a number between 0 and 1 for confidence.

Do not include the schema definition, explanations,
Markdown, or additional keys.
"""

test_cases = [
    "Find Dune",
    "Reserve a book",
    "Is Dune available and what are my fines?"
]

for model in [MODEL_A, MODEL_B]:

    print("\n" + "=" * 60)
    print("MODEL:", model)

    for message in test_cases:

        print("\nCustomer:", message)

        try:
            result = generate_json(
                model=model,
                system_prompt=system_prompt,
                user_message=message
            )

            raw = result["raw_output"]

            valid, parsed, errors = validate_understanding(raw)

            print("Valid:", valid)
            print("Output:", raw)

            if errors:
                print("Validation errors:", errors)

        except Exception as exc:
            print("ERROR:", type(exc).__name__, str(exc))
