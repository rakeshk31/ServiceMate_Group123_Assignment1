"""
ServiceMate Task 2 supplementary audit.
Reads the existing Task 2 JSONL/CSV outputs and gold cases.
Makes NO LLM/API calls and does not modify the original experiment files.

Run from the project root:
    python task2_supplementary_audit.py

Optional:
    python task2_supplementary_audit.py --csv experiments/task2/groq_task2_results_<RUN_ID>.csv
    python task2_supplementary_audit.py --cases task2_llm_cases.json
"""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def load_json_output(raw):
    if not raw:
        return None
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


def expected_missing_fields(case, request_index):
    """
    Derive a transparent supplementary expectation from the gold slots.
    This is NOT a new official gold label:
      - search_book needs a title when no title is supplied;
      - availability/reservation needs either title or ID;
      - if both are absent, both are listed as missing, matching the
        current prompt/schema convention used in this project.
    """
    intents = case["expected_intents"]
    titles = case["expected_titles"]
    ids = case["expected_book_ids"]

    if request_index >= len(intents):
        return None

    intent = intents[request_index]
    title = titles[request_index]
    book_id = ids[request_index]

    if intent == "search_book":
        return ["book_title"] if title is None and book_id is None else []
    if intent in ("check_availability", "reserve_book"):
        if title is None and book_id is None:
            return ["book_title", "book_id"]
        return []
    return []


def same_list(a, b):
    return isinstance(a, list) and a == b


def audit_record(row, case):
    output = load_json_output(row.get("raw_output", ""))
    if output is None or row.get("status") != "success":
        return {
            "missing_fields_auditable": False,
            "missing_fields_exact": None,
            "clarification_consistent": None,
            "unsupported_parts_presence_correct": None,
            "root_request_missing_fields_consistent": None,
            "supplementary_notes": "No validator-approved JSON output",
        }

    requests = output.get("requests", [])
    expected_intents = case["expected_intents"]
    expected_count = len(expected_intents)

    per_request_checks = []
    if len(requests) == expected_count:
        for i, request in enumerate(requests):
            expected = expected_missing_fields(case, i)
            if expected is not None:
                per_request_checks.append(
                    same_list(request.get("missing_fields"), expected)
                )
    missing_exact = (
        all(per_request_checks) if per_request_checks else None
    )

    # Consistency check: any missing fields at either level should imply
    # clarification. This is a structural consistency check, not a gold score.
    root_missing = output.get("missing_fields", [])
    request_missing = [
        field
        for request in requests
        for field in request.get("missing_fields", [])
    ]
    any_missing = bool(root_missing or request_missing)
    clarification = output.get("needs_clarification")
    clarification_consistent = (
        isinstance(clarification, bool) and clarification == any_missing
    )

    # Gold data defines out_of_scope intent, but not exact unsupported text.
    # Therefore score presence/absence only, not exact wording.
    expects_unsupported = "out_of_scope" in expected_intents
    actual_unsupported = output.get("unsupported_parts", [])
    unsupported_presence = (
        bool(actual_unsupported) == expects_unsupported
        if isinstance(actual_unsupported, list)
        else False
    )

    # Root missing_fields should be the ordered union of request-level fields.
    union = []
    for field in request_missing:
        if field not in union:
            union.append(field)
    root_consistent = same_list(root_missing, union)

    notes = []
    if len(requests) != expected_count:
        notes.append(
            f"request_count={len(requests)}; expected={expected_count}; "
            "request-level missing-field comparison skipped"
        )
    if missing_exact is False:
        notes.append("request-level missing_fields differ from derived expectation")
    if clarification_consistent is False:
        notes.append("clarification flag conflicts with missing-field presence")
    if unsupported_presence is False:
        notes.append("unsupported_parts presence conflicts with out_of_scope gold label")
    if root_consistent is False:
        notes.append("root missing_fields differs from union of request-level fields")

    return {
        "missing_fields_auditable": len(requests) == expected_count,
        "missing_fields_exact": missing_exact,
        "clarification_consistent": clarification_consistent,
        "unsupported_parts_presence_correct": unsupported_presence,
        "root_request_missing_fields_consistent": root_consistent,
        "supplementary_notes": "; ".join(notes),
    }


def pct(values):
    eligible = [v for v in values if isinstance(v, bool)]
    if not eligible:
        return ""
    return round(sum(eligible) / len(eligible) * 100, 2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--csv",
        default=None,
        help="Existing experiment CSV. If omitted, newest groq_task2_results_*.csv is used.",
    )
    parser.add_argument(
        "--cases",
        default="task2_llm_cases.json",
        help="Gold-case JSON path (default: task2_llm_cases.json).",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    cases_path = Path(args.cases)
    if not cases_path.is_absolute():
        cases_path = root / cases_path
    if not cases_path.exists():
        raise FileNotFoundError(f"Gold cases file not found: {cases_path}")

    if args.csv:
        csv_path = Path(args.csv)
        if not csv_path.is_absolute():
            csv_path = root / csv_path
    else:
        candidates = sorted(
            (root / "experiments" / "task2").glob("groq_task2_results_*.csv"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not candidates:
            raise FileNotFoundError(
                "No groq_task2_results_*.csv found under experiments/task2. "
                "Pass the existing CSV with --csv."
            )
        csv_path = candidates[0]

    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    case_map = {case["case_id"]: case for case in cases}

    rows = []
    with csv_path.open("r", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            case = case_map.get(row.get("case_id"))
            if case is None:
                continue
            result = audit_record(row, case)
            rows.append({**row, **result})

    if not rows:
        raise RuntimeError("No matching experiment rows found.")

    out_csv = csv_path.with_name(csv_path.stem + "_supplementary_audit.csv")
    out_json = csv_path.with_name(csv_path.stem + "_supplementary_summary.json")

    fieldnames = list(rows[0].keys())
    with out_csv.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    grouped = defaultdict(list)
    for row in rows:
        key = (row["model"], row["prompt_version"], row["approach"])
        grouped[key].append(row)

    summaries = []
    for (model, version, approach), group in sorted(grouped.items()):
        summaries.append({
            "model": model,
            "prompt_version": version,
            "approach": approach,
            "rows": len(group),
            "request_missing_fields_exact_pct": pct(
                [r["missing_fields_exact"] for r in group]
            ),
            "clarification_consistency_pct": pct(
                [r["clarification_consistent"] for r in group]
            ),
            "unsupported_parts_presence_pct": pct(
                [r["unsupported_parts_presence_correct"] for r in group]
            ),
            "root_request_missing_fields_consistency_pct": pct(
                [r["root_request_missing_fields_consistent"] for r in group]
            ),
            "rows_with_notes": sum(bool(r["supplementary_notes"]) for r in group),
        })

    summary = {
        "purpose": "Supplementary offline audit; no model/API calls made.",
        "source_csv": str(csv_path),
        "gold_cases": str(cases_path),
        "rows_audited": len(rows),
        "important_caveat": (
            "Missing-field expectations are derived from the supplied gold slots "
            "and the current ServiceMate intent convention. They are supplementary "
            "derived labels, not original assignment gold labels. Unsupported-parts "
            "scoring checks presence only, not exact wording. Clarification "
            "consistency is structural, not a replacement for gold clarification accuracy."
        ),
        "conditions": summaries,
        "outputs": {
            "audit_csv": out_csv.name,
            "summary_json": out_json.name,
        },
    }
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"Rows audited: {len(rows)}")
    print(f"Audit CSV: {out_csv}")
    print(f"Summary JSON: {out_json}")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
