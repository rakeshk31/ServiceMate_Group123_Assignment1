
import os
import json

from dotenv import load_dotenv
from groq import Groq

# Load environment variables from .env
load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY not found. Check your .env file."
    )

# Initialize Groq client once
client = Groq(api_key=API_KEY)

# Models used in our controlled experiments
MODEL_A = "openai/gpt-oss-20b"
MODEL_B = "qwen/qwen3.8-27b"


def generate_json(
    model: str,
    system_prompt: str,
    user_message: str
):
    """
    Send a request to a selected Groq model
    and return the generated JSON and usage metadata.
    """

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_message
            }
        ],
        temperature=0,
        max_completion_tokens=1200,
        response_format={
            "type": "json_object"
        }
    )

    raw_output = response.choices[0].message.content or ""

    # Parse JSON separately so parsing failures remain visible
    parsed_output = json.loads(raw_output)

    usage = response.usage

    return {
        "model": model,
        "parsed_output": parsed_output,
        "raw_output": raw_output,
        "input_tokens": usage.prompt_tokens if usage else None,
        "output_tokens": usage.completion_tokens if usage else None,
        "total_tokens": usage.total_tokens if usage else None
    }
