"""Task 5(a,b): compare two models and test compact-prompt optimisation.
Requires OPENAI_API_KEY and the openai package. API calls are billable.
"""
import csv, json, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from task5_model_eval import MODEL_CHOICES, call_model, score_prediction, summarize

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "experiments" / "task5_test_cases.csv"
OUT = ROOT / "experiments" / "task5_model_comparison_results.json"

if not os.getenv("OPENAI_API_KEY"):
    raise SystemExit("Set OPENAI_API_KEY before running. This experiment makes billable API calls.")
client = __import__("openai").OpenAI()
with CASES.open(encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))

runs = {}
for model in MODEL_CHOICES:
    for variant, optimized in [("baseline_prompt", False), ("optimized_prompt", True)]:
        # Run baseline prompt for both models (5a); optimized prompt is run for both
        # to show whether the prompt change generalises. The chosen model comparison
        # is based on baseline_prompt; 5b compares its two prompt variants.
        key = f"{model}:{variant}"
        records = []
        for row in rows:
            result = call_model(client, model, row["user_message"], optimized=optimized)
            result.update({"case_id": row["case_id"], "user_message": row["user_message"]})
            result.update(score_prediction(result["parsed"], row))
            records.append(result)
            print(f"{key} {row['case_id']}: {result['latency_ms']} ms, {result['total_tokens']} tokens")
        runs[key] = {"summary": summarize(records), "records": records}

payload = {
    "models": MODEL_CHOICES,
    "dataset": str(CASES.name),
    "method": "Same 30 fixed cases; sequential API calls; measured provider token usage and wall-clock latency.",
    "runs": runs,
}
OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
print("\nSaved", OUT)
for key, value in runs.items(): print(key, json.dumps(value["summary"], indent=2))
