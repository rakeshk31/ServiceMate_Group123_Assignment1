
import json
import time
import sys

from pathlib import Path
from datetime import datetime

# --------------------------------------------------
# 1. Project imports
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

import task3_react
from context_manager import build_context


# --------------------------------------------------
# 2. Experiment configuration
# --------------------------------------------------

OUTPUT = Path("experiments/task1/task1d_lifecycle_trace.json")

CUSTOMER_ID = "C100"
TASK_ID = "TASK1D-" + datetime.now().strftime("%Y%m%d%H%M%S%f")
MESSAGE = "Find The Alchemist"


tool_events = []
observation_events = []


# --------------------------------------------------
# 3. Token estimation utility
# --------------------------------------------------

def estimate_tokens(text):
    """
    Match ServiceMate's character-based token approximation.
    This is not an actual model tokenizer.
    """
    return max(1, (len(str(text)) + 3) // 4)


def safe_result_summary(result):

    summary = {
        key: result[key]
        for key in (
            "status",
            "book_id",
            "title",
            "available",
            "unpaid_total",
            "reservation_id",
            "reservation_status",
            "error"
        )
        if key in result
    }

    if "books" in result:
        summary["books"] = [
            {
                "id": book.get("id"),
                "title": book.get("title"),
                "available": book.get("available")
            }
            for book in result["books"]
        ]

    return summary


# --------------------------------------------------
# 4. Instrument actual tool execution
# --------------------------------------------------

def instrument_tool(tool_name):

    original = getattr(task3_react, tool_name)

    def wrapped(*args, **kwargs):

        started = time.perf_counter()

        result = original(*args, **kwargs)

        elapsed_ms = round(
            (time.perf_counter() - started) * 1000, 3
        )

        safe_summary = safe_result_summary(result)

        # Estimate tool input and output token sizes.
        # Raw input is measured but never stored.
        input_text = json.dumps(
            {"args": args, "kwargs": kwargs},
            default=str
        )

        output_text = json.dumps(
            safe_summary,
            ensure_ascii=False
        )

        tool_events.append({
            "tool": tool_name,
            "status": result.get("status", "unknown"),
            "duration_ms": elapsed_ms,
            "input_estimated_tokens": estimate_tokens(input_text),
            "output_estimated_tokens": estimate_tokens(output_text),
            "result_summary": safe_summary
        })

        return result

    setattr(task3_react, tool_name, wrapped)


for name in (
    "tool_search_books",
    "tool_check_availability",
    "tool_check_fines",
    "tool_reserve_book"
):
    instrument_tool(name)


# --------------------------------------------------
# 5. Capture ReAct observations
# --------------------------------------------------

original_observe = task3_react._observe


def capture_observation(task_id, step, result):

    safe_summary = safe_result_summary(result)

    observation_text = json.dumps(
        {
            "step": step,
            "result": safe_summary
        },
        ensure_ascii=False
    )

    observation_events.append({
        "step": step,
        "status": result.get("status", "unknown"),
        "estimated_tokens": estimate_tokens(observation_text),
        "result_summary": safe_summary
    })

    return original_observe(task_id, step, result)


task3_react._observe = capture_observation


# --------------------------------------------------
# 6. Understand stage
# --------------------------------------------------

understand_data = {
    "user_request": MESSAGE,
    "intent": "book_search_and_availability",
    "method": "Deterministic request and keyword processing"
}

understand_tokens = estimate_tokens(
    json.dumps(understand_data, ensure_ascii=False)
)


# --------------------------------------------------
# 7. Measure context budget separately
# --------------------------------------------------

_, _, context_report = build_context(
    user=MESSAGE,
    history="",
    memory="",
    tool_results=""
)


# --------------------------------------------------
# 8. Execute actual ReAct workflow
# --------------------------------------------------

started = time.perf_counter()

result = task3_react.run_react(
    customer_id=CUSTOMER_ID,
    message=MESSAGE,
    task_id=TASK_ID
)

total_duration_ms = round(
    (time.perf_counter() - started) * 1000, 3
)


# --------------------------------------------------
# 9. Read persisted task state
# --------------------------------------------------

saved = task3_react.load_task(TASK_ID, CUSTOMER_ID)

state = (
    json.loads(saved["state_json"])
    if saved
    else {}
)


# --------------------------------------------------
# 10. Calculate lifecycle stage token estimates
# --------------------------------------------------

plan = state.get("plan", [])

plan_tokens = estimate_tokens(
    json.dumps(plan, ensure_ascii=False)
)

act_input_tokens = sum(
    event["input_estimated_tokens"]
    for event in tool_events
)

act_output_tokens = sum(
    event["output_estimated_tokens"]
    for event in tool_events
)

act_tokens = act_input_tokens + act_output_tokens

observe_tokens = sum(
    event["estimated_tokens"]
    for event in observation_events
)

response_message = result.get("message", "")

respond_tokens = estimate_tokens(response_message)


stage_token_estimates = {
    "understand": {
        "estimated_tokens": understand_tokens,
        "measurement": "Request and interpreted intent"
    },
    "plan": {
        "estimated_tokens": plan_tokens,
        "measurement": "Serialized execution plan"
    },
    "act": {
        "estimated_tokens": act_tokens,
        "input_tokens": act_input_tokens,
        "output_tokens": act_output_tokens,
        "measurement": "Serialized tool inputs and safe tool outputs"
    },
    "observe": {
        "estimated_tokens": observe_tokens,
        "measurement": "Serialized observations received from tools"
    },
    "respond": {
        "estimated_tokens": respond_tokens,
        "measurement": "Final response text"
    }
}


# --------------------------------------------------
# 11. Build experiment evidence
# --------------------------------------------------

evidence = {

    "experiment": "Task 1(d) - ServiceMate lifecycle trace",

    "scenario": MESSAGE,

    "customer_id": CUSTOMER_ID,

    "task_id": TASK_ID,

    "execution_mode": "Deterministic ReAct-style workflow",

    "token_estimation_method": {
        "formula": "ceil(character_count / 4)",
        "source": "ServiceMate character-based approximation",
        "actual_llm_tokens": False,
        "note": (
            "These are software-based estimates. "
            "The workflow does not invoke an LLM."
        )
    },

    "lifecycle": {

        "understand": understand_data,

        "plan": plan,

        "act": tool_events,

        "observe": observation_events,

        "respond": {
            "status": result.get("status"),
            "message": response_message
        }
    },

    "stage_token_estimates": stage_token_estimates,

    "persisted_state": {
        "status": saved.get("status") if saved else None,
        "steps": state.get("steps", []),
        "book_id": state.get("book_id"),
        "book_title": state.get("book_title"),
        "available": state.get("available")
    },

    "context_budget_estimate": {
        "measurement_scope": (
            "Separate initial-request estimate. "
            "Not a measurement of tokens consumed "
            "by the ReAct workflow."
        ),
        "report": context_report
    },

    "total_execution_duration_ms": total_duration_ms,

    "limitations": [
        "Token counts are character-based estimates, not model tokenizer measurements.",
        "The workflow uses deterministic Python orchestration, not an LLM planner.",
        "Stage estimates measure serialized text representations, not internal computation.",
        "Act and Observe may represent the same tool output at different stages; do not add them as unique tokens.",
        "Understand and Plan stage durations are not independently measured.",
        "Context budget measurement is separate from the ReAct execution path."
    ]
}


# --------------------------------------------------
# 12. Save evidence
# --------------------------------------------------

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

OUTPUT.write_text(
    json.dumps(evidence, indent=2, ensure_ascii=False),
    encoding="utf-8"
)


# --------------------------------------------------
# 13. Display execution summary
# --------------------------------------------------

print("\nTASK 1(d) EXPERIMENT COMPLETED")

print("Task ID:", TASK_ID)
print("Workflow status:", result.get("status"))
print("Tools executed:", len(tool_events))
print("Execution duration (ms):", total_duration_ms)

print("\nLIFECYCLE TOKEN ESTIMATES:")

for stage, details in stage_token_estimates.items():
    print(
        stage.upper(),
        ":", details["estimated_tokens"],
        "estimated tokens"
    )

print("\nSEPARATE CONTEXT BUDGET:")
print("Estimated tokens:", context_report["estimated_tokens"])
print("Within budget:", context_report["within_budget"])

print("\nEVIDENCE SAVED TO:", OUTPUT)

print("\nFINAL RESPONSE:")
print(response_message)
