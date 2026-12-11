
"""Gemini adapter for ServiceMate request understanding.

The model interprets customer requests.
Python validation and orchestration control all actions.
"""

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from generation_config import GENERATION_CONFIG, REPAIR_CONFIG
from llm_recovery import understand_with_recovery

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY is missing. Configure it in the project .env file."
    )

client = genai.Client(api_key=API_KEY)


def load_prompt():
    return (
        ROOT / "prompts" / "system_prompt_v2.txt"
    ).read_text(encoding="utf-8")


def load_schema():
    return json.loads(
        (ROOT / "schemas" / "intent_schema.json")
        .read_text(encoding="utf-8")
    )


EXAMPLES = [
    (
        "Find The Alchemist",
        {
            "requests": [{
                "intent": "search_book",
                "book_title": "The Alchemist",
                "book_id": None,
                "missing_fields": []
            }],
            "needs_clarification": False,
            "missing_fields": [],
            "unsupported_parts": [],
            "confidence": 0.99
        }
    ),
    (
        "Reserve a book",
        {
            "requests": [{
                "intent": "reserve_book",
                "book_title": None,
                "book_id": None,
                "missing_fields": ["book_title", "book_id"]
            }],
            "needs_clarification": True,
            "missing_fields": ["book_title"],
            "unsupported_parts": [],
            "confidence": 0.96
        }
    )
]


def build_contents(message, approach):
    contents = []

    if approach == "few_shot":
        for user_example, expected_output in EXAMPLES:
            contents.append(
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=user_example)]
                )
            )
            contents.append(
                types.Content(
                    role="model",
                    parts=[types.Part.from_text(
                        text=json.dumps(expected_output)
                    )]
                )
            )

    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=message)]
        )
    )

    return contents


def call_gemini(message, approach="few_shot", repair=False, model=None):
    prompt = load_prompt()

    if repair:
        prompt += (
            "\nReturn corrected JSON only. "
            "Follow the required ServiceMate response structure."
        )

    settings = REPAIR_CONFIG if repair else GENERATION_CONFIG

    config = types.GenerateContentConfig(
        system_instruction=prompt,
        temperature=settings["temperature"],
        top_p=settings["top_p"],
        max_output_tokens=settings["max_tokens"],
        response_mime_type="application/json"
    )

    response = client.models.generate_content(
        model=model or MODEL,
        contents=build_contents(message, approach),
        config=config
    )

    return response.text or ""


def understand(message, approach="few_shot", model=None):
    """Understand a message using Gemini and the validated recovery workflow."""
    selected_model = model or MODEL

    def model_call(text, approach, repair, model):
        return call_gemini(
            text,
            approach=approach,
            repair=repair,
            model=model or selected_model,
        )

    return understand_with_recovery(
        message,
        model_call=model_call,
        approach=approach,
        model=selected_model,
    )
