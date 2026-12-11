
import os
from dotenv import load_dotenv
from groq import Groq

# Load API key from project-root .env
load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError("GROQ_API_KEY not found. Check your .env file.")

client = Groq(api_key=api_key)

print("Connected to Groq API.")
print("\nModels available to your account:\n")

models = client.models.list()

for model in sorted(models.data, key=lambda item: item.id):
    print(model.id)
