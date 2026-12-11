# ServiceMate V16 — Task 6: Special Challenge and Engineering Improvement

**Course:** AIMLCZG521 — Conversational AI  
**Assignment:** Group Assignment 1  
**Group:** 123  
**Variant:** V16 — Library Services with Small Context Window

---

## 6.1 Special Challenge: Enforcing the 3,000-Token Context Limit

### Challenge

The V16 special challenge requires the complete prompt to remain within a maximum context window of 3,000 tokens, including a 400-token response reserve.

ServiceMate implements context-budget enforcement in `context_manager.py`. The `build_context()` function constructs the prompt sections, estimates their token usage, and removes lower-priority context when the total exceeds the configured limit.

The implementation includes:

- 3,000-token maximum context.
- 400-token response reserve.
- 400-token overhead reserve.
- Section-level token estimates.
- Context-trimming records.
- A content-free report of removed sections.

The `servicemate.py` function `fit_context()` delegates to `context_manager.build_context()`.

### Token estimation

The implementation uses a reproducible character-based approximation:

\[
\operatorname{tok}(s)=\max(1,\lceil |s|/4 \rceil)
\]

This provides consistent estimates for the context-budget experiment. It is not an exact model-specific tokenizer measurement.

### Trimming policy

The context manager follows a defined priority:

1. Preserve system instructions and the current user request.
2. Remove the oldest conversation-history lines first.
3. Remove memory content if the context still exceeds the limit.
4. Remove tool-result content next.
5. If necessary, truncate the suffix of an exceptionally long user request while retaining its beginning.
6. Truncate the system-instruction prefix only as a final fallback.

The response and overhead reserves remain fixed.

The context report records the estimated total, usage by section, removed sections, and estimated tokens removed. It does not record the discarded customer text.

### Context stress-test results

The experiment is implemented in `experiments/task6_context_stress.py`. Its results are stored in `experiments/task6_context_results.json`.

| Test case | Expected behaviour | Recorded result |
|---|---|---|
| Normal interaction | Remain below 3,000 tokens without trimming. | 963 estimated tokens; no sections removed. |
| Long conversation history | Remove oldest history while preserving the current request. | 2,942 estimated tokens; 63 history lines removed. |
| Extremely long current request | Remain within the limit and record truncation. | Exactly 3,000 estimated tokens; user-request suffix truncated. |

All three test cases recorded:

`within_budget: true`

### Edge-case handling

The extremely long user-message test is important because removing all lower-priority history, memory, and tool output may still be insufficient to fit an unusually large current request.

In this case, the implementation preserves the beginning of the request and truncates its suffix. This prioritizes the initial request context while maintaining the configured budget.

The trimming report records the affected section and estimated tokens removed.

---

## 6.2 Engineering Improvement: TTL Cache for Read-Only Operations

### Improvement overview

In addition to context-budget enforcement, ServiceMate implements a time-to-live (TTL) cache for frequently repeated read-only library operations.

The implementation is provided in `read_cache.py`.

The cache is used for:

- Book catalogue searches.
- Customer fine lookups.

The cache lifetime is 30 seconds.

### Cache behaviour

| Operation | Cache behaviour |
|---|---|
| Book search | Uses a normalized search-query key. |
| Fine lookup | Uses a customer-specific key. |
| Successful reservation | Invalidates the book-search cache because availability may have changed. |
| Reservation write | Always executes through the database operation; it is not served from cache. |

Customer-specific fine cache keys prevent one customer's cached result from being used for another customer.

Reservation confirmation and database idempotency remain authoritative. The cache is used only to reduce repeated read-only lookup work.

### Why caching was selected

Repeated identical read-only queries can execute the same SQLite lookup multiple times.

A short-lived cache avoids unnecessary repeated queries while preserving the existing tool and database boundaries.

The cache also demonstrates two important engineering concepts:

- Time-based cache expiration.
- Cache invalidation after a data-changing operation.

### Benchmark methodology

The benchmark is implemented in:

`experiments/task6_cache_benchmark.py`

The recorded experiment performed:

- 30 uncached SQLite searches.
- 30 cached lookups after warming the cache.
- Measurement of mean and median lookup latency.

The recorded results are stored in:

`experiments/task6_cache_results.json`

### Measured benchmark results

| Metric | Uncached | Cached |
|---|---:|---:|
| Repeated lookups | 30 | 30 |
| Mean lookup latency | 0.0621 ms | 0.0042 ms |
| Median lookup latency | 0.0574 ms | 0.0038 ms |

The recorded mean latency reduction is:

\[
\frac{0.0621-0.0042}{0.0621}\times100
=93.24\%
\]

The experiment JSON records a mean latency reduction of **93.18%**, based on its underlying benchmark values before rounding.

The cache therefore demonstrated a substantial reduction in local lookup latency in this microbenchmark.

This result measures local SQLite lookup performance. It does not measure or establish a reduction in remote model inference latency.

---

## 6.3 Automated Test Evidence

The Task 6 test suite covers:

- Context usage within the 3,000-token limit.
- Long-history trimming.
- Extremely long user-message handling.
- Cache-hit consistency.
- TTL expiration.
- Cache invalidation.

The recorded Task 6 test suite passed **5/5 tests**.

The broader recorded project test run passed **34 tests**.

The relevant experiment and test files are:

| File | Purpose |
|---|---|
| `context_manager.py` | Context construction and trimming. |
| `read_cache.py` | TTL cache implementation. |
| `experiments/task6_context_stress.py` | Context stress-test execution. |
| `experiments/task6_context_results.json` | Context stress-test results. |
| `experiments/task6_cache_benchmark.py` | Cache benchmark execution. |
| `experiments/task6_cache_results.json` | Cache benchmark results. |
| `tests/test_task6.py` | Task 6 automated tests. |

---

## 6.4 Design Trade-offs and Limitations

### Context management

- The token estimator uses a four-characters-per-token approximation rather than a model-specific tokenizer.
- An exceptionally long current request can be truncated after lower-priority context has been removed.
- The context report records section names and token estimates rather than discarded customer text.

### TTL cache

- The cache is process-local and resets when the application restarts.
- A multi-worker deployment would require a shared cache or independent per-worker caches.
- Cache lifetime and benchmark results are demonstration settings rather than production service-level guarantees.
- Cache performance depends on the lookup workload and runtime environment.

---

## Task 6 Summary

ServiceMate addresses the V16 small-context-window challenge through a dedicated context manager that enforces a 3,000-token estimated budget, including response and overhead reserves.

The stress tests demonstrate bounded context usage for normal interactions, long conversation histories, and exceptionally long user requests. The context manager also records which sections were trimmed and the corresponding estimated token reductions.

The additional TTL cache improves repeated read-only catalogue and fine lookups. The recorded local benchmark reports a 93.18% reduction in mean lookup latency.

Together, context-budget enforcement and read-through caching demonstrate two engineering improvements: controlled prompt-context growth and reduced repeated database lookup work.

---

## Assignment Requirement Mapping

| Task 6 requirement | Document section |
|---|---|
| V16 context-window challenge | Section 6.1 |
| Context trimming and edge-case handling | Section 6.1 |
| Code-level engineering improvement | Section 6.2 |
| Measured improvement | Section 6.2 |
| Automated test evidence | Section 6.3 |
| Design trade-offs and limitations | Section 6.4 |