
"""Task 5(c): Monthly cost estimate using measured Groq experiment data."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SOURCE = (
    ROOT / "experiments" / "task2" /
    "groq_task2_summary_servicemate_task2_groq_20261210.json"
)

OUTPUT = (
    ROOT / "experiments" /
    "task5_monthly_cost_estimate.json"
)

DAILY_REQUESTS = 100
DAYS_PER_MONTH = 30

MODEL = "qwen/qwen3.8-27b"

# Groq published standard rates, USD per 1 million tokens.
# Recheck before submission and production deployment.
PRICES = {
    "input": 0.80,
    "output": 4.00,
}

if not SOURCE.exists():
    raise SystemExit(f"Experiment results not found: {SOURCE}")

data = json.loads(SOURCE.read_text(encoding="utf-8"))

conditions = data["conditions"]

def find_condition(approach):
    for item in conditions:
        if (
            item["model"] == MODEL
            and item["prompt_version"] == "v2"
            and item["approach"] == approach
        ):
            return item

    raise ValueError(f"Missing Qwen V2 condition: {approach}")


def estimate(condition):
    cases = condition["cases_attempted"]
    monthly_requests = DAILY_REQUESTS * DAYS_PER_MONTH

    avg_input = condition["input_tokens_total"] / cases
    avg_output = condition["output_tokens_total"] / cases

    monthly_input = avg_input * monthly_requests
    monthly_output = avg_output * monthly_requests

    input_cost = (
        monthly_input * PRICES["input"] / 1_000_000
    )
    output_cost = (
        monthly_output * PRICES["output"] / 1_000_000
    )

    return {
        "model": MODEL,
        "prompt_version": condition["prompt_version"],
        "approach": condition["approach"],
        "evaluation_cases": cases,
        "valid_output_rate_pct": condition["valid_output_rate_pct"],
        "intent_accuracy_pct": condition[
            "intent_accuracy_valid_outputs_pct"
        ],
        "entity_accuracy_pct": condition[
            "entity_accuracy_valid_outputs_pct"
        ],
        "clarification_accuracy_pct": condition[
            "clarification_accuracy_valid_outputs_pct"
        ],
        "mean_latency_ms": condition["mean_latency_ms"],
        "average_input_tokens_per_request": round(avg_input, 2),
        "average_output_tokens_per_request": round(avg_output, 2),
        "monthly_requests": monthly_requests,
        "monthly_input_tokens": round(monthly_input),
        "monthly_output_tokens": round(monthly_output),
        "input_rate_usd_per_million": PRICES["input"],
        "output_rate_usd_per_million": PRICES["output"],
        "monthly_input_cost_usd": round(input_cost, 6),
        "monthly_output_cost_usd": round(output_cost, 6),
        "monthly_total_cost_usd": round(input_cost + output_cost, 6),
    }


# Few-shot is the baseline; zero-shot removes the examples.
before = estimate(find_condition("few_shot"))
after = estimate(find_condition("zero_shot"))

savings = (
    before["monthly_total_cost_usd"]
    - after["monthly_total_cost_usd"]
)

savings_pct = (
    savings / before["monthly_total_cost_usd"] * 100
    if before["monthly_total_cost_usd"] else 0
)

payload = {
    "experiment": "Task 5(c) Groq monthly cost projection",
    "source_experiment": data["run_id"],
    "provider": data["provider"],
    "model": MODEL,
    "assumptions": {
        "daily_requests": DAILY_REQUESTS,
        "days_per_month": DAYS_PER_MONTH,
        "monthly_requests": DAILY_REQUESTS * DAYS_PER_MONTH,
        "one_model_call_per_request": True,
        "retries_and_tool_calls_included": False,
        "currency": "USD",
    },
    "pricing_source": "Groq published model pricing, checked 11 December 2026",
    "before_optimization": before,
    "after_optimization": after,
    "monthly_savings_usd": round(savings, 6),
    "monthly_savings_percent": round(savings_pct, 2),
    "limitations": [
        "Projection scales the measured 30-case average to 3000 monthly requests.",
        "Actual traffic and response lengths may vary.",
        "Retries, tool calls, hosting, taxes and currency conversion are excluded.",
        "Qwen model availability and pricing must be rechecked.",
    ],
}

OUTPUT.write_text(
    json.dumps(payload, indent=2),
    encoding="utf-8"
)

print(json.dumps(payload, indent=2))
print(f"\nSaved evidence: {OUTPUT}")
