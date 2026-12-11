# ServiceMate V16 — Task 1: System Design

**Course:** AIMLCZG521 — Conversational AI  
**Assignment:** Group Assignment 1  
**Group:** 123  
**Variant:** V16 — Library Services with Small Context Window

---

## 1(a) Service Description

### Service overview

ServiceMate is a conversational library-services assistant that enables registered library customers to perform common library operations through a chat interface.

The system supports three primary services:

1. **Book search**
   - Search the library catalogue by title, author, or keyword.
   - Return matching book details, including book ID, title, author, and availability.
   - Request clarification when a search is ambiguous or insufficient.

2. **Book reservation**
   - Identify the requested book and check its availability.
   - Validate the customer and book identifiers.
   - Obtain explicit customer confirmation before making a reservation.
   - Return a reservation reference only after the database confirms success.
   - Prevent duplicate operations through idempotency keys.

3. **Fine checking**
   - Retrieve fine records for the selected customer.
   - Calculate and display the outstanding fine amount.
   - Keep customer records isolated from other customers.

### Functional and safety requirements

ServiceMate follows these operational rules:

- A reservation requires explicit customer confirmation.
- An unavailable book cannot be reserved.
- Invalid customer and book identifiers are rejected.
- Repeated reservation requests must not create duplicate reservations.
- Customer-specific records must be accessed within the selected customer's scope.
- A successful reservation is reported only after the database operation succeeds.
- Requests outside the supported library services receive an appropriate scope response.
- Context preparation must respect the 3,000-token V16 limit, including reserved response and overhead capacity.

---

## 1(b) System Architecture

### Architecture overview

ServiceMate uses a layered architecture that separates the user interface, workflow orchestration, tool execution, persistent storage, memory, and context management.

The Streamlit application delegates conversational requests to the deterministic ReAct-style workflow. The workflow coordinates library tools, observes their results, and persists task state so that multi-step operations can continue across application interactions.

The project also retains a deterministic baseline through `servicemate.py`, which provides direct intent routing and context-budget enforcement.

### Architecture diagram
![alt text](Architecture.png)

### Component responsibilities

| Component | File / Function | Responsibility |
|---|---|---|
| User interface | `app.py` | Provides customer selection, chat interaction, book selection, reservation confirmation, cancellation, and library sidebar operations. |
| Workflow orchestrator | `task3_react.py` — `run_react()` | Coordinates multi-step requests, tool execution, observations, confirmation, and task resumption. |
| Tool layer | `task3_tools.py` | Validates inputs and exposes customer-scoped library operations. |
| Book search | `tool_search_books()` | Searches the catalogue and returns matching book records. |
| Availability | `tool_check_availability()` | Validates the customer and book ID before checking availability. |
| Fine retrieval | `tool_check_fines()` | Retrieves fine records for the selected customer and calculates the unpaid total. |
| Reservation | `tool_reserve_book()` | Requires confirmation and a valid idempotency key before creating a reservation. |
| Baseline service | `servicemate.py` — `run_turn()` | Provides deterministic intent routing and direct tool execution. |
| Context management | `context_manager.py` — `build_context()` | Estimates context size, preserves reserved capacity, and removes lower-priority context when required. |
| Conversation memory | `memory_manager.py` | Maintains short-term conversation state and consent-based long-term preferences. |
| Persistent storage | SQLite — `connect()` | Stores customers, books, loans, reservations, fines, memory, conversation state, and agent tasks. |
| Event logging | `servicemate.py` — `log()` | Records operational events and context-budget information using a privacy-conscious field allowlist. |

### Key design decisions

**1. Streamlit for the interface**

Streamlit provides a lightweight conversational interface and supports interactive controls for selecting books, confirming reservations, and cancelling operations.

**2. SQLite for persistence**

SQLite provides relational storage for the controlled library dataset. It supports transactional reservation operations and persistent customer, memory, and task records without requiring a separate database server.

**3. Separation of orchestration and tools**

The orchestrator determines the sequence of operations, while the tool layer performs validated library actions. This separation makes individual operations easier to test and maintain.

**4. Persistent workflow state**

The `agent_tasks` table stores task identifiers, customer identifiers, workflow status, and serialized state. This allows an interrupted multi-step operation to resume using its saved task identifier and customer context.

**5. Separate short-term and long-term memory**

Conversation state and saved preferences are maintained separately. Short-term state retains a limited number of recent turns, while long-term preferences require customer consent and are stored persistently.

**6. Explicit context-budget enforcement**

The context manager accounts for system instructions, current user input, conversation history, memory, tool output, response reserve, and overhead reserve. It prioritizes preserving system instructions and the current request while trimming lower-priority context.

**7. Deterministic workflow control**

The current orchestration uses deterministic planning and explicit conditions rather than an autonomous LLM planner. This provides predictable execution and makes safety conditions, tool outcomes, and state transitions testable.

### Architectural alternatives

| Alternative | Design decision | Rationale |
|---|---|---|
| One function for all library operations | Separate tools | Independent validation, execution, and testing are easier to maintain. |
| Remote database server | SQLite | The controlled assignment dataset does not require additional database infrastructure. |
| Unbounded conversation history | Bounded context | Prevents context growth from exceeding the V16 budget. |
| Automatically storing every conversation as memory | Consent-based preferences | Limits persistent personal information to deliberately saved preferences. |
| Immediate reservation without confirmation | Explicit confirmation gate | Prevents unintended database changes. |
| Fully autonomous planning for every request | Deterministic routing and constrained workflow | Simple requests do not require unnecessary planning, while multi-step requests retain controlled execution. |

---

## 1(c) Selection of Orchestration Pattern

The orchestration pattern is selected according to the number of steps, dependencies between actions, and potential impact of the requested operation.

| Customer request | Suitable pattern | Execution approach |
|---|---|---|
| "Find The Alchemist." | Direct tool call | Search the catalogue and return matching records. |
| "Find books by A.P.J. Abdul Kalam." | Direct tool call | Search using the author name. |
| "How much fine do I have?" | Direct tool call | Retrieve the current customer's fine records and calculate the unpaid total. |
| "Is The Alchemist available?" | Sequential workflow | Search for the book, then check availability. |
| "Reserve The Alchemist." | Constrained multi-step workflow | Search, check availability, request confirmation, and reserve after approval. |
| "Find The Alchemist and reserve it if available." | ReAct-style workflow | Observe search and availability results before deciding whether to request confirmation and reserve. |
| "Check my fine and find The Alchemist." | Multiple read-only tool calls | Execute the fine and search operations and present both results. |
| "Tell me the latest cricket score." | Out-of-scope response | Respond without invoking library tools. |

### Why direct routing is suitable for simple requests

A catalogue search or fine enquiry has a clear intent and can be completed through a single read-only operation. A direct tool call reduces unnecessary orchestration and provides predictable execution.

### Why a ReAct-style workflow is suitable for reservations

A reservation has dependent steps:

1. Identify the requested book.
2. Check availability.
3. Ask the customer to confirm the reservation.
4. Execute the reservation only after confirmation.
5. Observe the database result.
6. Return the reservation outcome.

The next action depends on the previous tool result. For example, an unavailable book must not proceed to reservation. A request requiring clarification must not proceed until the customer provides a valid selection.

### Implemented orchestration behaviour

The implementation in `task3_react.py` follows a deterministic ReAct-style sequence:

- **Think / Plan:** Select the required tool sequence based on the request.
- **Act:** Execute the appropriate validated tool.
- **Observe:** Inspect the tool result and update the task state.
- **Continue or stop:** Request clarification, request confirmation, report failure, or complete the task.

This is a constrained ReAct-style workflow, not an autonomous LLM-driven planning loop. Its control flow is implemented in Python and its task state is persisted in SQLite.

---

## 1(d) Agent Lifecycle

ServiceMate's workflow lifecycle consists of five stages.

| Stage | Purpose |
|---|---|
| Understand | Identify the customer request, intent, entities, and missing information. |
| Plan | Determine the required tools and their execution order. |
| Act | Execute the selected tools using validated inputs. |
| Observe | Inspect tool outputs, errors, and database results. |
| Respond | Return a result grounded in the observed outcome. |

### Lifecycle example: Multi-step book availability request

**Customer request:** "Is The Alchemist available?"

The lifecycle trace below uses the recorded Task 1(d) execution, which searched for *The Alchemist* and checked its availability.

| Stage | Execution | Recorded evidence |
|---|---|---|
| Understand | Interpret the book enquiry and identify the title. | Request identified as a book lookup. |
| Plan | Select book search followed by availability verification. | Two tool operations selected. |
| Act | Execute catalogue search and availability check. | Both tool operations executed. |
| Observe | Inspect the returned catalogue and availability results. | The Alchemist, book ID `B001`, was reported unavailable. |
| Respond | Return the observed result to the customer. | "The Alchemist is currently unavailable." |

**Execution summary**

| Metric | Recorded value |
|---|---:|
| Task ID | `TASK1D-20261211160914029163` |
| Workflow status | Completed |
| Tool operations | 2 |
| Execution duration | 85.893 ms |
| Overall estimated context usage | 941 tokens |
| Maximum context budget | 3,000 tokens |
| LLM token usage | Not applicable to this deterministic execution |

### Lifecycle-stage token estimates

The lifecycle trace includes character-based token estimates for the individual stages.

| Lifecycle stage | Estimated tokens |
|---|---:|
| Understand | 35 |
| Plan | 10 |
| Act | 65 |
| Observe | 63 |
| Respond | 10 |

The stage figures are estimates derived from the recorded execution. Act and Observe include overlapping tool-interaction information; therefore, these values should not be summed as independent token consumption. The overall context estimate is reported separately.

### Reservation lifecycle and confirmation

A reservation is a data-changing operation, so ServiceMate uses an explicit confirmation gate.

| Step | System behaviour | Expected outcome |
|---|---|---|
| Book identification | Search the catalogue and identify the selected book. | A valid book record is identified. |
| Availability check | Verify the book's availability. | Unavailable books stop the workflow. |
| Confirmation request | Present the selected book and request customer approval. | The task enters `awaiting_confirmation`. |
| Customer approval | Receive explicit confirmation. | The workflow can continue. |
| Reservation execution | Call the reservation tool with a stable request key. | Database transaction creates the reservation. |
| Observation | Inspect the tool response. | Success or failure is identified from the database result. |
| Customer response | Present the reservation reference only on success. | The response reflects the actual operation outcome. |

The workflow also supports ambiguous book selection, persistent cancellation, customer-scoped task retrieval, and duplicate-request protection.

### Context-budget management

The V16 context manager uses a maximum context budget of 3,000 estimated tokens, including:

| Context component | Budget / policy |
|---|---:|
| System instructions | 500 tokens |
| Current user input | 300 tokens |
| Conversation history | 700 tokens |
| Long-term memory | 300 tokens |
| Tool results | 400 tokens |
| Response reserve | 400 tokens |
| Overhead reserve | 400 tokens |
| **Total** | **3,000 tokens** |

The implementation uses a reproducible character-based approximation:

`tok(s) = max(1, ceil(len(s) / 4))`

When the context exceeds the limit, the context manager applies this trimming order:

1. Oldest conversation-history content.
2. Memory content.
3. Tool-result content.
4. The suffix of the current user request, if necessary.
5. The prefix of system instructions, as a final fallback.

The response and overhead reserves remain fixed. The context report records the estimated total, section-level usage, removed sections, and whether the final context is within budget.

These values are estimates rather than exact model-tokenizer measurements.

---

## Task 1 Summary

ServiceMate V16 uses a layered architecture for conversational library services. The Streamlit interface delegates multi-step requests to a deterministic ReAct-style orchestrator, which invokes validated tools and persists workflow state in SQLite. Simple read-only requests are handled through direct routing, while reservations use a controlled workflow with availability checks, explicit confirmation, and idempotency protection.

The system also separates short-term conversation state from consent-based long-term memory and provides context-budget management for the 3,000-token V16 constraint. The recorded lifecycle trace demonstrates a completed two-tool workflow, with stage-level estimates and an overall context estimate.

The design emphasizes predictable execution, customer-scoped operations, observable tool outcomes, and controlled handling of data-changing actions.

---

## Assignment Requirement Mapping

| Task 1 requirement | Document section |
|---|---|
| 1(a) Service description and key functions | Section 1(a) |
| 1(b) Architecture and component responsibilities | Section 1(b) |
| 1(c) Orchestration-pattern selection and rationale | Section 1(c) |
| 1(d) Lifecycle stages, execution example, and token estimates | Section 1(d) |
| V16 small-context-window constraint | Sections 1(b) and 1(d) |