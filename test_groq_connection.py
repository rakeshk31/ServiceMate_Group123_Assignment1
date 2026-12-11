
from groq_eval_client import generate_json

system_prompt = """
You are ServiceMate, a library service assistant.

Identify the user's intent.

Allowed intents:
- search_book
- check_availability
- reserve_book
- check_fines
- out_of_scope

Return a JSON object with:
- intent
- book_title
- book_id

Return JSON only.
"""

user_message = "Search for The Hobbit"

result = generate_json(system_prompt, user_message)

print("Model:", result["model"])
print("Parsed output:", result["parsed_output"])
print("Raw output:", result["raw_output"])
print("Input tokens:", result["input_tokens"])
print("Output tokens:", result["output_tokens"])
print("Total tokens:", result["total_tokens"])
