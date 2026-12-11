"""Small deterministic ReAct-style workflow with persisted resumable state."""
from __future__ import annotations
import json, re, uuid
from datetime import datetime
from servicemate import connect, log
from task3_tools import (tool_search_books, tool_check_availability,
                         tool_check_fines, tool_reserve_book, stable_request_key)

def _save(task_id, customer_id, status, state):
    c=connect()
    try:
        c.execute("""INSERT INTO agent_tasks(task_id,customer_id,status,state_json,updated_at)
        VALUES(?,?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET
        status=excluded.status,state_json=excluded.state_json,updated_at=excluded.updated_at""",
        (task_id,customer_id,status,json.dumps(state),datetime.now().isoformat()))
        c.commit()
    finally: c.close()

def load_task(task_id, customer_id):
    c=connect()
    try:
        row=c.execute("SELECT * FROM agent_tasks WHERE task_id=? AND customer_id=?",(task_id,customer_id)).fetchone()
        return dict(row) if row else None
    finally: c.close()

def _observe(task_id, step, result):
    log({"type":"react_observation","task_id":task_id,"step":step,"result":result})


def run_react(
    customer_id,
    message,
    confirm=False,
    task_id=None,
    selected_book_id=None,
    cancel=False
):
    """
    Deterministic ReAct-style workflow with:
    - Persistent task state
    - Multi-step tool execution
    - Human confirmation
    - Ambiguous book selection
    - Persistent cancellation
    """
    task_id = task_id or "T-" + uuid.uuid4().hex[:10]

    state = {
        "message": message,
        "steps": [],
        "book_id": None,
        "book_title": None,
        "confirmation_received": bool(confirm)
    }

    m = message.lower()
    log({
        "type": "react_start",
        "task_id": task_id,
        "customer_id": customer_id,
        "message": message
    })

    # Load previously saved state when resuming a task.
    saved = load_task(task_id, customer_id)

    if saved:
        state = json.loads(saved["state_json"])
        current_status = saved["status"]
    else:
        current_status = None

        # THINK / PLAN
        if any(w in m for w in ("fine", "dues", "penalty")):
            state["plan"] = ["check_fines"]
        else:
            state["plan"] = ["search_books", "check_availability"]

            if any(w in m for w in ("reserve", "borrow")):
                state["plan"].append("reserve_book")

        _save(task_id, customer_id, "running", state)

    # Do not allow a completed or cancelled task to be resumed.
    if current_status in ("completed", "cancelled", "failed"):
        return {
            "status": current_status,
            "task_id": task_id,
            "message": f"This task is already {current_status}.",
            "state": state
        }

    # PERSISTENT CANCELLATION
    if cancel:
        state["confirmation_received"] = False
        _save(task_id, customer_id, "cancelled", state)

        log({
            "type": "react_cancelled",
            "task_id": task_id,
            "customer_id": customer_id
        })

        return {
            "status": "cancelled",
            "task_id": task_id,
            "message": "Reservation cancelled. No changes were made."
        }

    # HANDLE CUSTOMER SELECTION AFTER AMBIGUOUS SEARCH
    if selected_book_id is not None:
        matches = state.get("matches", [])

        selected = next(
            (
                book for book in matches
                if book["id"] == selected_book_id
            ),
            None
        )

        if not selected:
            return {
                "status": "needs_clarification",
                "task_id": task_id,
                "message": "Please select one of the book IDs returned by the search.",
                "state": state
            }

        state["book_id"] = selected["id"]
        state["book_title"] = selected["title"]
        state.pop("matches", None)

        _save(task_id, customer_id, "running", state)

        _observe(
            task_id,
            "book_selection",
            {
                "selected_book_id": selected["id"],
                "selected_book_title": selected["title"]
            }
        )

    if confirm:
        state["confirmation_received"] = True

    # FINES WORKFLOW
    if (
        "check_fines" in state.get("plan", [])
        and "check_fines" not in state["steps"]
    ):
        result = tool_check_fines(customer_id)
        state["steps"].append("check_fines")
        _observe(task_id, "check_fines", result)

        if result["status"] != "ok":
            state["error"] = result
            _save(task_id, customer_id, "failed", state)

            return {
                "status": "failed",
                "task_id": task_id,
                "message": "I could not retrieve your fines. No change was made.",
                "state": state
            }

        _save(task_id, customer_id, "completed", state)

        total = result["unpaid_total"]

        return {
            "status": "completed",
            "task_id": task_id,
            "message": f"Your unpaid fines total ₹{total:.2f}.",
            "result": result
        }

    # SEARCH BOOKS
    if "search_books" not in state["steps"] and not state.get("book_id"):

        query = message

        # Remove the request prefix while retaining the book title.
        query = re.sub(
            r"(?i)^\s*(?:please\s+)?(?:search\s+for|search|find|look\s+for|reserve|borrow)\s+",
            "",
            query
        )

        # Remove follow-up actions so compound requests leave only the title.
        query = re.sub(
            r"(?i)\s+and\s+(?:then\s+)?(?:reserve|borrow)\b.*$",
            "",
            query
        )
        query = re.sub(
            r"(?i)\s+and\s+(?:then\s+)?(?:check\s+(?:the\s+)?)?(?:availability|if\s+available)\b.*$",
            "",
            query
        )

        # Detect requests that explicitly state that the book title is missing.
        missing_title = re.search(
            r"(?i)\b(?:without\s+(?:a\s+)?title|no\s+title|title\s+unknown)\b",
            message
        )

        query = " ".join(query.split()).strip(" ?.,")

        if missing_title or not query:
            state["status"] = "needs_clarification"
            _save(task_id, customer_id, "needs_clarification", state)

            return {
                "status": "needs_clarification",
                "task_id": task_id,
                "message": "Which book would you like me to reserve? Please provide its title.",
                "state": state
            }

        result = tool_search_books(query)

        state["steps"].append("search_books")
        _observe(task_id, "search_books", result)

        if result["status"] != "ok" or not result["books"]:
            state["error"] = result
            _save(task_id, customer_id, "failed", state)

            return {
                "status": "failed",
                "task_id": task_id,
                "message": "I could not find a matching book. Please check the title; I have not made a reservation.",
                "state": state
            }

        matches = result["books"]

        # Ask the customer to choose when multiple matches exist.
        if len(matches) > 1:
            state["matches"] = matches

            _save(
                task_id,
                customer_id,
                "needs_clarification",
                state
            )

            return {
                "status": "needs_clarification",
                "task_id": task_id,
                "message": (
                    "I found multiple matching books. "
                    "Please select the book ID."
                ),
                "state": state
            }

        state["book_id"] = matches[0]["id"]
        state["book_title"] = matches[0]["title"]

        _save(task_id, customer_id, "running", state)

    # CHECK AVAILABILITY
    if "check_availability" not in state["steps"]:

        result = tool_check_availability(
            customer_id,
            state["book_id"]
        )

        state["steps"].append("check_availability")
        _observe(task_id, "check_availability", result)

        if result["status"] != "ok":
            state["error"] = result
            _save(task_id, customer_id, "failed", state)

            return {
                "status": "failed",
                "task_id": task_id,
                "message": "Availability could not be verified. I will not attempt a reservation.",
                "state": state
            }

        state["available"] = result["available"]

        _save(task_id, customer_id, "running", state)

        if not result["available"]:
            _save(task_id, customer_id, "completed", state)

            return {
                "status": "completed",
                "task_id": task_id,
                "message": f"{state['book_title']} is currently unavailable.",
                "result": result,
                "state": state
            }

    # RESERVATION WORKFLOW
    if "reserve_book" in state.get("plan", []):

        if not state.get("confirmation_received"):

            _save(
                task_id,
                customer_id,
                "awaiting_confirmation",
                state
            )

            return {
                "status": "awaiting_confirmation",
                "task_id": task_id,
                "message": (
                    f"Please confirm: reserve "
                    f"{state['book_title']} ({state['book_id']})?"
                ),
                "state": state
            }

        key = stable_request_key(
            customer_id,
            state["book_id"],
            task_id
        )

        result = tool_reserve_book(
            customer_id,
            state["book_id"],
            True,
            key
        )

        state["steps"].append("reserve_book")
        _observe(task_id, "reserve_book", result)

        if result.get("status") not in ("success", "already_processed"):
            state["error"] = result
            _save(task_id, customer_id, "failed", state)

            return {
                "status": "failed",
                "task_id": task_id,
                "message": "The reservation was not completed. Please try again later or choose another book.",
                "result": result,
                "state": state
            }

        _save(task_id, customer_id, "completed", state)

        return {
            "status": "completed",
            "task_id": task_id,
            "message": (
                f"Reservation confirmed for {state['book_title']}. "
                f"Reference: {result.get('reservation_id', 'already processed')}"
            ),
            "result": result,
            "state": state
        }

    _save(task_id, customer_id, "completed", state)

    return {
        "status": "completed",
        "task_id": task_id,
        "message": (
            f"{state['book_title']} is "
            f"{'available' if state.get('available') else 'unavailable'}."
        ),
        "state": state
    }
