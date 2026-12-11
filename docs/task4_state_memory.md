# ServiceMate V16 — Task 4: Conversation State and Memory

**Course:** AIMLCZG521 — Conversational AI  
**Assignment:** Group Assignment 1  
**Group:** 123  
**Variant:** V16 — Library Services

---

## 4(a) Conversation State Management

### Design

ServiceMate stores conversation state outside the language-model interaction using SQLite. This separates persistent application state from the context supplied to the assistant.

The `conversation_state` table stores state using `customer_id` as its primary key.

The implementation is provided in `memory_manager.py`.

| Function | Responsibility |
|---|---|
| `load_state(customer_id)` | Retrieves the saved state for a customer. |
| `save_state(customer_id, state)` | Persists the customer's state in SQLite. |
| `append_turn(customer_id, role, text)` | Adds a conversation turn and retains the latest six turns. |
| `clear_session(customer_id)` | Resets the customer's short-term conversation state. |
| `short_term_summary(turns)` | Produces a compact summary from the latest three turns. |

The default conversation state contains:

- Recent conversation turns.
- Pending action.
- Last identified intent.

The database persists independently of the application process. The application can therefore retrieve stored state after a restart.

### Example state progression

| Interaction | State transition |
|---|---|
| Customer searches for The Alchemist | Search request is identified and the conversation turn is recorded. |
| Catalogue returns a matching book | The observed result can be used by the workflow. |
| Customer requests a reservation | A reservation task is created and its confirmation state is maintained by the workflow. |
| Customer confirms | The reservation workflow continues and records its result. |

The ReAct workflow stores its multi-step execution state separately in the `agent_tasks` table. This distinguishes conversational history from the state of an individual operation.

### Design rationale

Persisting application state outside the model avoids depending on the model's context window for continuity. It also allows the system to retrieve only the information required for a particular interaction.

Transient conversation state is bounded to six turns through `append_turn()`. This limits unnecessary context growth.

---

## 4(b) Short-Term Memory Strategies

Short-term memory provides the context needed to interpret recent interactions.

Three common strategies were considered:

| Strategy | Description | Advantages | Trade-offs |
|---|---|---|---|
| Full conversation history | Retains all previous turns. | Preserves the complete dialogue. | Context usage grows with conversation length. |
| Sliding window | Retains a fixed number of recent turns. | Predictable and bounded context size. | Earlier information may be lost. |
| Compact summary | Retains selected facts from previous interactions. | Reduces context usage while preserving important information. | Exact wording and intermediate details may be lost. |

### ServiceMate implementation

The `append_turn()` function retains the latest six turns by default.

The `short_term_summary()` function produces a compact representation from the latest three turns.

This provides two levels of context reduction:

1. A bounded conversation history.
2. A smaller summary when a compact context representation is required.

The summary is generated from the stored turn content. It is a deterministic text summary, not an LLM-generated summary.

### Design rationale

A sliding window is straightforward to implement and provides predictable memory growth. A compact summary can preserve selected state-bearing information when the full dialogue is unnecessary.

The appropriate strategy depends on the task. A reservation workflow should retain the selected book and confirmation state as structured application data rather than depending exclusively on conversational text.

---

## 4(c) Long-Term Memory

### Storage design

Long-term memory is stored in the SQLite `memory` table.

Each preference is stored as an individual key-value record associated with a customer.

| Field | Purpose |
|---|---|
| `customer_id` | Associates the preference with a customer. |
| `key` | Identifies the preference. |
| `value` | Stores the preference value. |
| `updated_at` | Records the last update timestamp. |

The composite key `(customer_id, key)` ensures that a customer has one current value for each preference key.

### Memory operations

| Function | Responsibility |
|---|---|
| `save_preference()` | Saves a preference after explicit consent. |
| `get_memories()` | Retrieves saved preferences for a customer. |
| `answer_memory_question()` | Returns the customer's currently saved preferences. |
| `retrieve_ranked()` | Ranks relevant preferences using keyword overlap and recency. |
| `forget_memory()` | Deletes a preference or all preferences for a customer. |

### Consent and updates

Saving a preference requires explicit consent.

For example:

`save_preference("C100", "preferred_category", "Science", consent=True)`

The function uses an SQLite UPSERT operation. When a preference key already exists, its value and timestamp are updated rather than creating another record.

This supports changed preferences without retaining multiple conflicting values for the same key.

### Memory retrieval

`retrieve_ranked()` uses keyword overlap between the query and stored preference keys and values. Recency is used as a secondary ranking criterion.

The retrieval operation is scoped to the supplied customer ID.

`answer_memory_question()` returns the preferences currently stored for that customer. If no preferences are available, it returns:

"I don't currently have any saved preferences for you."

This avoids claiming that the application remembers information that is not present in its memory store.

### Alternative storage approaches

| Approach | Evaluation |
|---|---|
| One key-value record per preference | Selected. Supports independent updates, deletion, and retrieval. |
| One free-text profile blob | Simpler to represent, but updating or deleting one preference can affect unrelated information. |

Individual key-value records provide more granular control over memory lifecycle and retrieval.

### Persistence and update evaluation

The Streamlit/SQLite memory demonstration used customer `C100`.

| Interaction | Observed result |
|---|---|
| Save `preferred_category = Science` with consent | Preference saved successfully. |
| Restart the application | Saved preference remained available. |
| Update the preference to `Technology` | Existing value was replaced. |
| Forget the preference | Memory record was deleted and the UI displayed an empty preference list. |

The observed save, restart, update, and forget interactions were performed on 11 December 2026.

This demonstrates persistence across an application restart and successful preference lifecycle operations. The recorded interactions were on the same calendar date; they do not establish a multi-date persistence test.

---

## 4(d) Privacy and Memory Deletion

### Privacy controls

ServiceMate applies the following controls:

1. **Explicit consent:** A preference is stored only when consent is supplied.
2. **Customer-scoped retrieval:** Memory queries are filtered by customer ID.
3. **Customer-scoped updates:** Preference updates apply only to the selected customer's record.
4. **Customer-scoped deletion:** Forget operations delete only the selected customer's preference records.
5. **Minimal logging:** The application logger uses an allowlist of operational fields rather than recording raw conversational content.

### Logging controls

The `log()` function in `servicemate.py` records selected operational fields, including:

- Event type.
- Intent.
- Status.
- Tool name.
- Workflow step.
- Task identifier.
- Estimated token usage.
- Context-budget information.
- Execution timing.

Raw messages, names, preference values, and customer IDs are excluded by the logger's field allowlist.

### Forget operation

`forget_memory(customer_id, key=None)` supports two operations:

- Delete one preference identified by its key.
- Delete all saved preferences for a customer.

When deleting an individual preference, the function also removes matching key/value references from saved short-term conversation text.

When deleting all preferences, the customer's saved conversation state is reset.

The implementation operates on the active SQLite memory and conversation-state records. It does not independently manage external database backups, exported copies, or external logging systems.

### Deletion evidence

The C100 demonstration showed:

1. A saved preference displayed in the application.
2. The preference remaining available after an application restart.
3. The updated preference replacing the previous value.
4. The preference no longer appearing after the forget operation.

This demonstrates deletion from the active application memory and associated saved conversation state.

---

## 4(e) Context Budget Management

### V16 constraint

ServiceMate implements a maximum estimated context size of 3,000 tokens.

The context manager is implemented in `context_manager.py` through `build_context()`.

### Context allocation

| Context component | Allocated tokens |
|---|---:|
| System instructions | 500 |
| Current user input | 300 |
| Conversation history | 700 |
| Long-term memory | 300 |
| Tool results | 400 |
| Response reserve | 400 |
| Overhead reserve | 400 |
| **Total** | **3,000** |

The response reserve and overhead reserve are fixed at 400 tokens each.

### Token estimation

The current implementation uses a reproducible character-based estimate:

\[
\operatorname{tok}(s)=\max(1,\lceil |s|/4 \rceil)
\]

This is an approximation of token usage. It is not an exact model-tokenizer measurement.

### Context-trimming strategy

The context manager applies the following trimming order when the estimated total exceeds the maximum:

1. Remove the oldest conversation-history lines.
2. Remove memory lines.
3. Remove tool-result lines.
4. Truncate the suffix of the current user request if necessary.
5. Truncate the beginning of the system instructions as a final fallback.

The implementation records removed sections and estimated tokens by section.

The response reserve and overhead reserve remain fixed.

### Context stress-test evidence

The recorded Task 6 context experiment includes the following cases:

| Test case | Estimated context usage | Observed trimming |
|---|---:|---|
| Normal interaction | 963 tokens | No context removal. |
| Long conversation history | 2,942 tokens | 63 history lines removed. |
| Extremely long current request | 3,000 tokens | User-request suffix truncated to remain within the limit. |

These results demonstrate that the context packer bounds estimated usage and records the sections affected by trimming.

### Alternative trimming approaches

| Strategy | Behaviour | Trade-off |
|---|---|---|
| FIFO trimming | Removes older content based on sequence. | Simple, but may remove useful recent information. |
| Priority-based trimming | Applies an explicit removal order to context sections. | Preserves higher-priority sections longer, but requires a defined priority policy. |

ServiceMate uses priority-based section trimming. Its current implementation prioritizes retaining system instructions and the beginning of the current request, while removing history, memory, and tool output before applying final truncation.

The current policy is deterministic and produces a content-free trimming report for operational inspection.

---

## Task 4 Summary

ServiceMate separates short-term conversation state, long-term customer preferences, and multi-step workflow state.

Short-term conversation state is stored in SQLite and bounded to the latest six turns. Long-term preferences are stored as individual customer-scoped key-value records and require explicit consent. Preference updates use UPSERT operations, while forget operations remove the selected memory and matching saved short-term text.

The memory demonstration showed successful persistence across an application restart, preference replacement, and deletion from the active application state.

The V16 context manager enforces a 3,000-token estimated budget, including response and overhead reserves. It applies a defined trimming order and records the sections and estimated token counts affected.

Together, these mechanisms provide bounded conversation context, persistent customer preferences, controlled memory operations, and observable context-budget management.

---

## Automated Test Evidence

The Task 4 automated test suite covers:

- Preference consent enforcement.
- Customer separation.
- Preference update behaviour.
- Memory deletion.
- Short-term state handling.
- Memory retrieval.
- Privacy-conscious logging.
- Context and state-related behaviour.

The Task 4 test suite passed **8/8 tests** in the recorded local test run.

---

## Assignment Requirement Mapping

| Task 4 requirement | Document section |
|---|---|
| Conversation state outside the model | Section 4(a) |
| Short-term memory alternatives | Section 4(b) |
| Long-term memory, updates, and retrieval | Section 4(c) |
| Privacy and forget operation | Section 4(d) |
| Context budget and trimming strategy | Section 4(e) |