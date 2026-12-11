"""Model-output validation and one-retry recovery orchestration.

This module is provider-independent so the recovery workflow can be tested
without making paid API calls. The caller supplies a model_call function.
"""

from validators import validate_understanding, recovery_response


def understand_with_recovery(message, model_call, approach="few_shot", model=None):
    """Call a model, validate its output, and allow exactly one repair attempt.

    Args:
        message: Original customer message.
        model_call: Callable accepting (message, approach, repair, model)
                    and returning raw model text.
        approach: Prompting approach passed to the provider adapter.
        model: Optional model identifier for response metadata.

    Returns a dictionary containing parsed output, raw output, attempt count,
    repair status, validation errors, and a safe recovery action when needed.
    Provider/API exceptions intentionally propagate to the caller so that
    transport failures are not misreported as validation failures.
    """
    raw = model_call(message, approach=approach, repair=False, model=model)
    ok, parsed, errors = validate_understanding(raw)

    if ok:
        return {
            "parsed": parsed,
            "raw": raw,
            "repaired": False,
            "attempts": 1,
            "errors": [],
            "recovery": None,
            "model": model,
            "status": "accepted",
        }

    recovery = recovery_response(errors, 1)
    repaired_raw = model_call(
        message + "\n\n" + recovery["instruction"],
        approach=approach,
        repair=True,
        model=model,
    )
    ok_after_repair, parsed_after_repair, repair_errors = validate_understanding(
        repaired_raw
    )

    if ok_after_repair:
        return {
            "parsed": parsed_after_repair,
            "raw": repaired_raw,
            "repaired": True,
            "attempts": 2,
            "errors": errors,
            "recovery": None,
            "model": model,
            "status": "recovered",
        }

    return {
        "parsed": None,
        "raw": repaired_raw,
        "repaired": True,
        "attempts": 2,
        "errors": repair_errors,
        "recovery": recovery_response(repair_errors, 2),
        "model": model,
        "status": "clarification_required",
    }
