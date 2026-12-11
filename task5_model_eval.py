"""Shared helpers for Task 5 model evaluation and measured cost."""
import json, os, re, time
from pathlib import Path
from openai import OpenAI
from validators import validate_understanding

ROOT = Path(__file__).parent
PRICES_USD_PER_MILLION = {
    # Standard API rates, USD per 1M tokens.
    "gpt-5.4-mini": {"input": 0.75, "output": 4.50},
    "gpt-5.2": {"input": 1.75, "output": 14.00},
}
MODEL_CHOICES = ["gpt-5.4-mini", "gpt-5.2"]

def load_prompt(optimized=False):
    name = "system_prompt_optimized.txt" if optimized else "system_prompt_v2.txt"
    return (ROOT / "prompts" / name).read_text(encoding="utf-8")

def parse_expected(row):
    return row.get("expected_entity", "").strip() or None

def call_model(client, model, user_text, optimized=False):
    messages = [{"role": "system", "content": load_prompt(optimized)}]
    if not optimized:
        # Reuse the same two few-shot examples as the existing Task 2 adapter.
        from llm_handler import EXAMPLES
        for user, answer in EXAMPLES:
            messages.extend([{"role": "user", "content": user},
                             {"role": "assistant", "content": json.dumps(answer)}])
    messages.append({"role": "user", "content": user_text})
    start = time.perf_counter()
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        response_format={"type": "json_object"},
        max_completion_tokens=350,
    )
    latency_ms = (time.perf_counter() - start) * 1000
    raw = response.choices[0].message.content or ""
    ok, parsed, errors = validate_understanding(raw)
    usage = response.usage
    input_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
    output_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
    return {
        "parsed": parsed if ok else None,
        "valid_json_schema": bool(ok),
        "validation_errors": errors,
        "latency_ms": round(latency_ms, 2),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "cost_usd": token_cost(model, input_tokens, output_tokens),
        "finish_reason": response.choices[0].finish_reason,
    }

def token_cost(model, input_tokens, output_tokens):
    rates = PRICES_USD_PER_MILLION[model]
    return (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000

def score_prediction(pred, row):
    if not pred:
        return {"intent_correct": False, "entity_correct": False, "missing_detail_correct": False}
    requests = pred.get("requests", [])
    expected_intent = row["expected_primary_intent"]
    primary = requests[0] if requests else {}
    intent_ok = primary.get("intent") == expected_intent
    expected_entity = parse_expected(row)
    observed = " ".join(str(x.get("book_title") or "") + " " + str(x.get("book_id") or "") for x in requests).lower()
    entity_ok = True if expected_entity is None else expected_entity.lower() in observed
    missing_expected = row.get("missing_detail_case", "False").strip().lower() == "true"
    missing_actual = bool(pred.get("needs_clarification"))
    missing_ok = missing_expected == missing_actual
    return {"intent_correct": intent_ok, "entity_correct": entity_ok,
            "missing_detail_correct": missing_ok}

def percentile(values, q):
    if not values: return 0.0
    vals = sorted(values)
    return round(vals[min(len(vals)-1, int((len(vals)-1)*q))], 2)

def summarize(records):
    n = len(records)
    def rate(k): return round(sum(bool(r[k]) for r in records)/n, 4) if n else 0
    lat = [r["latency_ms"] for r in records]
    return {
        "cases": n,
        "schema_valid_rate": rate("valid_json_schema"),
        "primary_intent_accuracy": rate("intent_correct"),
        "entity_accuracy": rate("entity_correct"),
        "missing_detail_accuracy": rate("missing_detail_correct"),
        "mean_latency_ms": round(sum(lat)/len(lat), 2) if lat else 0,
        "p50_latency_ms": percentile(lat, .50),
        "p95_latency_ms": percentile(lat, .95),
        "input_tokens": sum(r["input_tokens"] for r in records),
        "output_tokens": sum(r["output_tokens"] for r in records),
        "total_tokens": sum(r["total_tokens"] for r in records),
        "cost_usd": round(sum(r["cost_usd"] for r in records), 8),
    }
