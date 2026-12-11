"""Validate LLM understanding before any tool routing."""

import json
import re

ALLOWED = {
    "search_book",
    "check_availability",
    "reserve_book",
    "check_fines",
    "out_of_scope"
}

ROOT_KEYS = {
    "requests",
    "needs_clarification",
    "missing_fields",
    "unsupported_parts",
    "confidence"
}

REQUEST_KEYS = {
    "intent",
    "book_title",
    "book_id",
    "missing_fields"
}


def is_string_list(value):
    return isinstance(value, list) and all(
        isinstance(item, str) and item.strip()
        for item in value
    )


def validate_understanding(raw):
    errors = []

    try:
        obj = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, json.JSONDecodeError) as exc:
        return False, None, [f"invalid_json: {exc}"]

    if not isinstance(obj, dict):
        return False, None, ["root_must_be_object"]

    if set(obj) != ROOT_KEYS:
        errors.append("root_keys_must_match_schema")

    if any(k in obj for k in (
        "customer_id", "confirmed", "reservation_id"
    )):
        errors.append("model_must_not_supply_identity_or_authorization")

    requests = obj.get("requests")
    if not isinstance(requests, list) or not requests:
        errors.append("requests_must_be_nonempty_array")
        requests = []

    if not isinstance(obj.get("needs_clarification"), bool):
        errors.append("needs_clarification_must_be_boolean")

    if not is_string_list(obj.get("missing_fields")):
        errors.append("missing_fields_must_be_string_array")

    if not is_string_list(obj.get("unsupported_parts")):
        errors.append("unsupported_parts_must_be_string_array")

    conf = obj.get("confidence")
    if (
        not isinstance(conf, (int, float))
        or isinstance(conf, bool)
        or not 0 <= conf <= 1
    ):
        errors.append("confidence_out_of_range")

    for i, req in enumerate(requests):
        if not isinstance(req, dict):
            errors.append(f"request_{i}_must_be_object")
            continue

        if set(req) != REQUEST_KEYS:
            errors.append(f"request_{i}_keys_invalid")
            continue

        intent = req["intent"]

        if not isinstance(intent, str) or intent not in ALLOWED:
            errors.append(f"request_{i}_intent_invalid")
            continue

        title = req["book_title"]
        if title is not None and (
            not isinstance(title, str) or not title.strip()
        ):
            errors.append(f"request_{i}_book_title_invalid")

        book_id = req["book_id"]
        if book_id is not None and (
            not isinstance(book_id, str)
            or not re.fullmatch(r"B\d{3}", book_id)
        ):
            errors.append(f"request_{i}_book_id_invalid")

        missing = req["missing_fields"]
        if not is_string_list(missing):
            errors.append(f"request_{i}_missing_fields_invalid")
            continue

        if intent in {"reserve_book", "check_availability"}:
            if not title and not book_id:
                if not {"book_title", "book_id"}.intersection(missing):
                    errors.append(
                        f"request_{i}_missing_book_not_flagged"
                    )

        if missing and obj.get("needs_clarification") is not True:
            errors.append(
                f"request_{i}_missing_details_require_clarification"
            )

    if obj.get("missing_fields") and (
        obj.get("needs_clarification") is not True
    ):
        errors.append("missing_fields_require_clarification")

    return not errors, obj if not errors else None, errors


def recovery_response(errors, attempt):
    if attempt <= 1:
        return {
            "action": "repair_once",
            "instruction": (
                "Return only corrected JSON matching the schema. Fix: "
                + "; ".join(errors)
            )
        }

    return {
        "action": "clarify",
        "message": (
            "I couldn't safely understand that. Please restate "
            "one library request and include the book title or ID if relevant."
        )
    }
