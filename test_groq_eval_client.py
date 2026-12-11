
from groq_eval_client import (
    generate_json,
    MODEL_A,
    MODEL_B
)

SYSTEM_PROMPT = """
You are a library assistant.

Return one JSON object with these keys:
intent, book_title, book_id.

Use null for unknown values.
Do not include explanations.
"""

USER_MESSAGE = "Find the book Dune"

for model in [MODEL_A, MODEL_B]:

    print("\nTesting model:", model)

    result = generate_json(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        user_message=USER_MESSAGE
    )

    print("Parsed output:", result["parsed_output"])
    print("Input tokens:", result["input_tokens"])
    print("Output tokens:", result["output_tokens"])
