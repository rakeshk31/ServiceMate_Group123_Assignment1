
"""Compare priority-based and FIFO context truncation under the V16 budget."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from servicemate import MAX_CONTEXT, SYSTEM_PROMPT, tok

REPLY_RESERVE = 400
OVERHEAD_RESERVE = 400

# Each reserve is represented using the same character-based estimator
# used by the application's context manager.
RESERVES = {
    "reply_reserve": " " * (REPLY_RESERVE * 4),
    "overhead_reserve": " " * (OVERHEAD_RESERVE * 4),
}


SOURCE_PARTS = {
    "system": SYSTEM_PROMPT,
    "current_user": "Reserve The Alchemist after checking availability",

    # 40 lines: approximately 400 tokens.
    "old_history": "\n".join(
        "O" * 40 for _ in range(40)
    ),

    # 110 lines: approximately 1,100 tokens.
    "recent_history": "\n".join(
        "R" * 40 for _ in range(110)
    ),

    # 50 lines: approximately 500 tokens.
    "long_term_memory": "\n".join(
        "M" * 40 for _ in range(50)
    ),

    # 50 lines: approximately 500 tokens.
    "tool_results": "\n".join(
        "T" * 40 for _ in range(50)
    ),
}


STRATEGIES = {
    # Preserve recent context and authoritative tool output.
    "priority": [
        "old_history",
        "long_term_memory",
        "recent_history",
        "tool_results",
    ],
    # Remove context in chronological order.
    "fifo": [
        "old_history",
        "recent_history",
        "long_term_memory",
        "tool_results",
    ],
}


def remove_oldest_line(parts, key):
    """Remove one oldest line and return its estimated token count."""
    value = parts[key]

    if not value:
        return 0

    lines = value.splitlines()

    if len(lines) > 1:
        removed = lines.pop(0)
        parts[key] = "\n".join(lines)
    else:
        removed = value
        parts[key] = ""

    return tok(removed)


def run_strategy(name, removal_order):
    parts = SOURCE_PARTS.copy()
    removed = []
    removed_tokens = {key: 0 for key in parts}

    def total_tokens():
        return (
            sum(tok(value) for value in parts.values())
            + tok(RESERVES["reply_reserve"])
            + tok(RESERVES["overhead_reserve"])
        )

    # Remove lower-priority context until the input fits.
    for key in removal_order:
        while total_tokens() > MAX_CONTEXT and parts[key]:
            count = remove_oldest_line(parts, key)
            removed_tokens[key] += count
            removed.append(key)

    # Last resort: preserve the beginning of the current user request.
    if total_tokens() > MAX_CONTEXT and parts["current_user"]:
        old = parts["current_user"]
        other_tokens = (
            total_tokens() - tok(old)
        )
        allowed_tokens = max(1, MAX_CONTEXT - other_tokens)
        allowed_chars = allowed_tokens * 4

        parts["current_user"] = old[:allowed_chars]
        removed_tokens["current_user"] += tok(
            old[len(parts["current_user"]):]
        )
        removed.append("current_user_suffix")

    # Final fallback: truncate system instructions only if necessary.
    while total_tokens() > MAX_CONTEXT and parts["system"]:
        old = parts["system"]
        excess = total_tokens() - MAX_CONTEXT
        cut_chars = min(len(old), max(4, excess * 4))

        parts["system"] = old[cut_chars:]
        removed_tokens["system"] += tok(old[:cut_chars])
        removed.append("system_prefix")

    used = {
        key: tok(value)
        for key, value in parts.items()
    }
    used.update({
        "reply_reserve": REPLY_RESERVE,
        "overhead_reserve": OVERHEAD_RESERVE,
    })

    total = total_tokens()

    return {
        "strategy": name,
        "max_tokens": MAX_CONTEXT,
        "estimated_tokens": total,
        "reply_reserve_tokens": REPLY_RESERVE,
        "overhead_reserve_tokens": OVERHEAD_RESERVE,
        "input_context_tokens": total - REPLY_RESERVE - OVERHEAD_RESERVE,
        "used_by_part": used,
        "removed_sections": removed,
        "removed_tokens_by_section": removed_tokens,
        "within_budget": total <= MAX_CONTEXT,
    }


def main():
    results = {
        name: run_strategy(name, order)
        for name, order in STRATEGIES.items()
    }

    output = Path(__file__).with_name("token_budget_results.json")
    output.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(results, indent=2))
    print(f"\nSaved evidence: {output}")


if __name__ == "__main__":
    main()
