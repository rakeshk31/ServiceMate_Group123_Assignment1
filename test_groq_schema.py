
import json
from pathlib import Path
from jsonschema import validate, ValidationError

from groq_eval_client import generate_json

# Load the actual ServiceMate prompt and schema
prompt_path = Path("prompts/system_prompt_v2.txt")
schema_path = Path("schemas/intent_schema.json")

system_prompt = prompt_path.read_text(encoding="utf-8")
schema = json.loads(schema_path.read_text(encoding="utf-8"))

# Give the model the exact output contract
system_prompt += "\n\nReturn output matching this JSON Schema:\n"
system_prompt += json.dumps(schema, indent=2)

result = generate_json(
    system_prompt,
    "Search for The Hobbit"
)

output = result["parsed_output"]

print("\nModel:", result["model"])
print("\nOutput:")
print(json.dumps(output, indent=2))

try:
    validate(instance=output, schema=schema)
    print("\nSCHEMA VALIDATION: PASSED")
except ValidationError as exc:
    print("\nSCHEMA VALIDATION: FAILED")
    print("Reason:", exc.message)

print("\nToken usage:")
print("Input:", result["input_tokens"])
print("Output:", result["output_tokens"])
print("Total:", result["total_tokens"])
