
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Load environment variables from project root
ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

if not api_key:
    raise RuntimeError(
        "GEMINI_API_KEY not found. Check your project .env file."
    )

client = genai.Client(api_key=api_key)

print(f"Testing Gemini model: {model}")

response = client.models.generate_content(
    model=model,
    contents="Reply with exactly: ServiceMate Gemini connection successful."
)

print("\nGemini response:")
print(response.text)

print("\nConnection test completed.")
