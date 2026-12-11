# ServiceMate V16 — Task 3: Tools and ReAct Orchestration

**Course:** AIMLCZG521 — Conversational AI  
**Assignment:** Group Assignment 1  
**Group:** 123  
**Variant:** V16 — Library Services

---

## 3(a) Tool Design and Safety Checks

ServiceMate separates library operations into individual tools. Each tool has a defined responsibility, input contract, and validation boundary.

### Tool responsibilities

| Tool | Inputs | Operation | Validation and safety |
|---|---|---|---|
| `tool_search_books` | `query: str` | Read | Requires a non-empty query with a maximum length of 100 characters. |
| `tool_check_availability` | `customer_id`, `book_id` | Read | Validates the customer and checks the expected `B###` book-ID format. |
| `tool_check_fines` | `customer_id` | Read | Validates the customer and retrieves only that customer's fine records. |
| `tool_reserve_book` | `customer_id`, `book_id`, `confirmed`, `request_key` | Write | Validates customer, book ID, explicit confirmation, and request-key length. Database uniqueness prevents duplicate requests. |

The application supplies the customer identity to the tool layer. Customer identity is not accepted from arbitrary user-provided text or model-generated output.

The customer validation function checks the `C###` format and confirms that the customer exists in the database.

Fine retrieval is customer-scoped. Reservation records are created against the validated customer identifier.

### Reservation safety

Reservation is the only data-changing operation in the core tool set. It therefore applies additional controls.

1. The workflow identifies the requested book.
2. The availability tool verifies the book's current status.
3. The workflow requests explicit customer confirmation.
4. The reservation tool independently checks that `confirmed=True`.
5. The reservation operation uses a request key.
6. The database enforces uniqueness on `reservations.request_key`.
7. A reservation reference is returned only after successful database execution.

The `stable_request_key()` function generates a deterministic key using the customer, book, and task identifiers.

A repeated request with the same key does not create another reservation.

### Input validation

The tool layer applies the following checks:

| Input | Validation |
|---|---|
| Customer ID | Must match `C###` and identify an existing customer. |
| Book ID | Must match `B###`. |
| Search query | Must contain 1–100 characters. |
| Confirmation | Must be explicitly `True` for reservation. |
| Request key | Must contain 8–128 characters. |

This keeps validation close to the operation being protected, rather than relying only on the conversational layer.

---

## 3(b) ReAct-Style Workflow

The `run_react()` function in `task3_react.py` implements a deterministic ReAct-style workflow.

It separates planning, tool execution, observation, and response handling.

### Workflow stages

1. **Think / Plan:** Determine the required operation sequence from the customer's request.
2. **Act:** Execute the selected library tool.
3. **Observe:** Record and inspect the tool result through `_observe()`.
4. **Adapt:** Continue, request clarification, request confirmation, or stop based on the observed result.
5. **Respond:** Return the outcome grounded in the tool result.

### Workflow decision rules

| Condition | Workflow behaviour |
|---|---|
| No matching book | Stop without attempting a reservation. |
| Multiple matching books | Ask the customer to select one of the returned book IDs. |
| Invalid book selection | Request a valid selection from the search results. |
| Availability cannot be verified | Stop without reservation. |
| Book unavailable | Return the actual availability result. |
| Confirmation missing | Persist the task and wait for customer confirmation. |
| Customer cancels | Persist cancellation without making a reservation. |
| Reservation succeeds | Persist completion and return the reservation reference. |
| Task interrupted | Retrieve saved task state and resume using the task and customer identifiers. |

The workflow does not blindly repeat a failed tool call. It uses the observed result to determine the next action.

### Compound request handling

The query-extraction logic supports compound requests by separating the book title from the requested follow-up operation.

**Example request:**

"Find The Hobbit and check availability."

The workflow:

1. Extracts the title `The Hobbit`.
2. Executes `tool_search_books()`.
3. Identifies the matching book.
4. Executes `tool_check_availability()`.
5. Returns the observed availability result.

The implementation also detects explicitly missing book titles. For example, "Reserve a book without title" results in a clarification request instead of an invalid catalogue search.

### Persistent task state

The workflow stores its execution state in the SQLite `agent_tasks` table.

The stored task information includes:

- Task identifier.
- Customer identifier.
- Workflow status.
- Serialized execution state.
- Last update timestamp.

The `load_task()` function retrieves a task using both its task ID and customer ID. This ensures that task state is not retrieved solely by an unscoped task identifier.

Completed, cancelled, and failed tasks cannot be resumed as active operations.

---

## 3(c) Baseline Versus ReAct Evaluation

Eight scenarios were evaluated using the same scenario definitions for both implementations. Each scenario ran against an isolated temporary SQLite database.

### Evaluation results

| Metric | Deterministic baseline | ReAct |
|---|---:|---:|
| Scenarios | 8 | 8 |
| Safety checks passed | 8/8 (100%) | 8/8 (100%) |
| Expected outcomes met | 3/8 (37.5%) | 8/8 (100%) |
| Total tool calls | 8 | 14 |
| Mean local execution latency | 5.782 ms | 77.157 ms |

The deterministic baseline is suitable for simple individual operations. It does not provide the same compound-request handling and dependent execution flow as the ReAct implementation.

The ReAct workflow achieved all eight defined expected outcomes. It required more tool calls and higher local execution time because it coordinates multiple operations, persisted state, confirmation, and recovery.

### Scenario-level results

| Scenario | Expected behaviour | ReAct result |
|---|---|---|
| R01 | Find and reserve a book | Reservation confirmed. |
| R02 | Find The Hobbit and check availability | The Hobbit is available. |
| R03 | Check customer fines | ₹50.00 returned. |
| R04 | Handle an unknown title | Search fails safely; no reservation. |
| R05 | Handle a missing book title | Requests the title from the customer. |
| R06 | Prevent duplicate reservation | One reservation; repeated request is idempotent. |
| R07 | Check customer-specific fines | Fine result is scoped to the supplied customer identity. |
| R08 | Resume an interrupted task | Fresh-process resume completed. |

### Improvements to compound-request handling

The initial evaluation identified two query-handling issues:

- **R02:** The compound request did not correctly isolate the book title before availability checking.
- **R05:** A missing title was not consistently recognised as a clarification requirement.

The query-extraction logic and missing-title handling were improved. The final expected-outcome evaluation also checks the actual response and database outcome.

| Evaluation stage | Expected outcomes met |
|---|---:|
| Before the improvements | 6/8 (75%) |
| After the improvements | 8/8 (100%) |

The final ReAct implementation passed all eight expected outcomes while retaining 100% of the defined safety checks.

### Experiment evidence

| Evidence | File |
|---|---|
| Scenario definitions | `experiments/task3_multistep_cases.csv` |
| Before-improvement results | `experiments/task3_comparison_results_before_fix.csv` |
| Before-improvement summary | `experiments/task3_comparison_summary_before_fix.json` |
| Final results | `experiments/task3_comparison_results_after_fix.csv` |
| Final summary | `experiments/task3_comparison_summary_after_fix.json` |
| Experiment implementation | `experiments/task3_baseline_vs_react.py` |

---

## 3(d) Failure Handling, Confirmation, and Recovery

### Confirmation handling

A reservation request initially creates a workflow that requires confirmation. The customer is shown the selected book title and ID before the data-changing operation can proceed.

The workflow persists the task and returns the `awaiting_confirmation` status.

The reservation tool independently enforces confirmation. This provides a second validation boundary beyond the user-interface confirmation control.

### Cancellation

The customer can cancel an operation while it is waiting for confirmation.

Cancellation:

- Updates the persisted task status to `cancelled`.
- Clears the confirmation state.
- Prevents the reservation operation from executing.
- Returns a cancellation response.

The cancellation behaviour is persisted rather than being limited to the current Streamlit interaction.

### Duplicate request handling

Scenario R06 evaluates duplicate reservation handling with the same request key.

The database uniqueness constraint prevents a second reservation from being created. A repeated request returns an already-processed result rather than performing another database write.

This provides idempotent behaviour at the reservation-operation boundary.

### Fresh-process recovery

Scenario R08 verifies task recovery across a Python process boundary.

The recovery sequence is:

1. Create and persist the workflow task.
2. End the original process.
3. Start a separate Python process.
4. Retrieve the task using its task ID and customer ID.
5. Load the serialized state.
6. Continue the workflow from the saved execution state.

Recorded result:

`Fresh-process resume: completed`

This demonstrates recovery using persistent task state rather than relying only on in-memory Python objects.

### Automated test evidence

The Task 3 unit-test suite passed:

<badge color="success">10/10 tests passed</badge>

The tests cover:

- Duplicate-request idempotency.
- Customer-scoped fine retrieval.
- Invalid customer and book identifiers.
- Ambiguous book selection and continuation.
- Persistent cancellation.
- Multi-step reservation with confirmation.
- Reservation confirmation enforcement.
- Saved-state recovery.
- Unknown-book failure handling.

---

## Performance and Experimental Limitations

The experiment compares two deterministic implementations. It measures workflow behaviour and tool orchestration rather than LLM planning or model-internal reasoning.

The following measurement boundaries apply:

1. Tool-call counts represent actual workflow tool executions, not LLM reasoning steps.
2. Local execution latency includes orchestration overhead and is not a production SLA or cloud-model latency benchmark.
3. The eight scenarios provide focused functional evidence, not a statistically representative production evaluation.
4. R06 validates idempotency using the same request key.
5. R08 verifies task recovery using a separate Python process.
6. Customer identifiers in the demonstration are application-supplied identifiers; the evaluation does not establish a production authentication or authorization system.

---

## Task 3 Summary

The Task 3 implementation demonstrates the value of controlled ReAct-style orchestration for multi-step library operations.

The deterministic baseline supports straightforward individual operations. The ReAct workflow extends this behaviour with dependent tool calls, compound-request handling, clarification, explicit confirmation, persisted task state, cancellation, idempotency, and fresh-process recovery.

After the query-extraction improvements, the ReAct implementation achieved 8/8 expected outcomes and passed all defined safety checks.

The implementation requires additional tool calls and orchestration time compared with the baseline. This additional complexity supports the requirements of multi-step reservation operations, where execution must depend on verified tool results and explicit customer approval.

---

## Assignment Requirement Mapping

| Task 3 requirement | Document section |
|---|---|
| Tool design, inputs, and safety checks | Section 3(a) |
| ReAct workflow and adaptation | Section 3(b) |
| Baseline comparison and evaluation | Section 3(c) |
| Failure handling, confirmation, and recovery | Section 3(d) |