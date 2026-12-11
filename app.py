
import uuid
import streamlit as st

from servicemate import (
    connect,
    search_books,
    availability,
    recall
)

from task3_react import run_react
from memory_manager import forget_memory

# --------------------------------------------------
# 1. APPLICATION CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="ServiceMate Library",
    page_icon="📚",
    layout="wide"
)

st.title("📚 ServiceMate — Library Assistant")
st.caption("BITS AIMLCZG521 · Group 123 · Variant V16")


# --------------------------------------------------
# 2. CUSTOMER SESSION MANAGEMENT
# --------------------------------------------------

customer = st.selectbox(
    "Demo customer",
    ["C100 — Asha", "C200 — Ravi"]
)

customer_id = customer.split(" — ")[0]

# Keep each customer's conversation separate.
if st.session_state.get("active_customer") != customer_id:

    st.session_state.active_customer = customer_id
    st.session_state.history = []
    st.session_state.pending_react_task = None

if "history" not in st.session_state:
    st.session_state.history = []

if "pending_react_task" not in st.session_state:
    st.session_state.pending_react_task = None


def add_message(role, content):
    """Add a message to the current customer's chat history."""

    st.session_state.history.append({
        "role": role,
        "content": content
    })


# --------------------------------------------------
# 3. DISPLAY CHAT HISTORY
# --------------------------------------------------

for msg in st.session_state.history:

    with st.chat_message(msg["role"]):
        st.write(msg["content"])


# --------------------------------------------------
# 4. HANDLE CUSTOMER MESSAGE THROUGH REACT
# --------------------------------------------------

question = st.chat_input(
    "Search books, reserve a book, or check fines..."
)

if question:

    add_message("user", question)

    # Create a unique ID for this agent task.
    task_id = "UI-" + uuid.uuid4().hex[:12]

    # Delegate execution to the ReAct orchestrator.
    output = run_react(
        customer_id=customer_id,
        message=question,
        confirm=False,
        task_id=task_id
    )

    reply = output.get(
        "message",
        "Sorry, I could not complete that request."
    )

    state = output.get("state", {})

    # Save pending confirmation details.
    if output.get("status") == "awaiting_confirmation":

        st.session_state.pending_react_task = {
            "kind": "confirm",
            "task_id": task_id,
            "message": question,
            "book_title": state.get("book_title"),
            "book_id": state.get("book_id")
        }

    # Save ambiguous search results for customer selection.
    elif (
        output.get("status") == "needs_clarification"
        and state.get("matches")
    ):

        st.session_state.pending_react_task = {
            "kind": "select",
            "task_id": task_id,
            "message": question,
            "matches": state["matches"]
        }

    add_message("assistant", reply)

    st.rerun()


# --------------------------------------------------
# 5. HANDLE PENDING REACT TASK
# --------------------------------------------------

pending = st.session_state.pending_react_task

if pending:

    # ----------------------------------------------
    # 5A. MULTIPLE BOOK SELECTION
    # ----------------------------------------------

    if pending["kind"] == "select":

        st.info(
            "Multiple books matched your search. "
            "Please select the book you want."
        )

        matches = pending["matches"]

        book_options = [
            book["id"] for book in matches
        ]

        selected_id = st.selectbox(
            "Select a book",
            options=book_options,
            format_func=lambda book_id: next(
                f"{book['id']} — {book['title']}"
                for book in matches
                if book["id"] == book_id
            ),
            key=f"book_selection_{pending['task_id']}"
        )

        if st.button(
            "Continue with selected book",
            type="primary"
        ):

            result = run_react(
                customer_id=customer_id,
                message=pending["message"],
                task_id=pending["task_id"],
                selected_book_id=selected_id
            )

            add_message(
                "assistant",
                result.get(
                    "message",
                    "Unable to continue the task."
                )
            )

            state = result.get("state", {})

            if result.get("status") == "awaiting_confirmation":

                st.session_state.pending_react_task = {
                    "kind": "confirm",
                    "task_id": pending["task_id"],
                    "message": pending["message"],
                    "book_title": state.get("book_title"),
                    "book_id": state.get("book_id")
                }

            elif result.get("status") == "needs_clarification":
                # Retain the task if clarification is still required.
                pass

            else:
                st.session_state.pending_react_task = None

            st.rerun()


    # ----------------------------------------------
    # 5B. RESERVATION CONFIRMATION
    # ----------------------------------------------

    elif pending["kind"] == "confirm":

        st.info(
            f"Please confirm reservation of "
            f"**{pending['book_title']}** "
            f"({pending['book_id']})."
        )

        confirm_col, cancel_col = st.columns(2)

        with confirm_col:

            if st.button(
                "Confirm reservation",
                type="primary"
            ):

                result = run_react(
                    customer_id=customer_id,
                    message=pending["message"],
                    confirm=True,
                    task_id=pending["task_id"]
                )

                reply = result.get(
                    "message",
                    "Reservation processing could not be completed."
                )

                add_message("assistant", reply)

                if result.get("status") != "awaiting_confirmation":
                    st.session_state.pending_react_task = None

                st.rerun()


        # ------------------------------------------
        # 5C. PERSISTENT TASK CANCELLATION
        # ------------------------------------------

        with cancel_col:

            if st.button("Cancel reservation"):

                result = run_react(
                    customer_id=customer_id,
                    message=pending["message"],
                    task_id=pending["task_id"],
                    cancel=True
                )

                add_message(
                    "assistant",
                    result.get(
                        "message",
                        "Reservation cancelled."
                    )
                )

                st.session_state.pending_react_task = None

                st.rerun()


# --------------------------------------------------
# 6. SIDEBAR LIBRARY TOOLS
# --------------------------------------------------

with st.sidebar:

    st.subheader("Library tools")

    # Catalogue search.
    search_term = st.text_input("Search catalogue")

    if st.button("Search", key="sidebar_search"):

        conn = connect()

        try:
            st.json(search_books(conn, search_term))

        finally:
            conn.close()


    # Availability lookup.
    book_id = st.text_input(
        "Check availability by Book ID",
        "B001"
    )

    if st.button(
        "Check availability",
        key="sidebar_availability"
    ):

        conn = connect()

        try:
            st.json(
                availability(
                    conn,
                    book_id.strip().upper()
                )
            )

        finally:
            conn.close()


    # Customer memory.
    st.subheader("Customer memory")

    conn = connect()

    try:
        st.json(recall(conn, customer_id))

    finally:
        conn.close()


    # Forget customer preferences.
    if st.button("Forget all saved preferences"):
        forget_memory(customer_id)
        st.session_state.history = []
        st.success("Saved preferences and conversation state deleted.")
        st.rerun()
