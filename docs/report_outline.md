# ServiceMate V16 — Technical Report (maximum 10 pages plus appendices)

## Cover and variant calculation
Group 123 → Variant V16 → Library Services → Small Context Window. Add all four BITS IDs, GitHub URL and demo video URL.

## 1. Design
Describe users and the three services: catalogue search, book reservation and fine lookup. State safety boundaries. Insert an architecture diagram matching actual modules. Explain why direct tool calls are used for simple lookups and a ReAct planner for dependent multi-step tasks.

## 2. Prompting and structured output
Include the initial and improved system prompts. Compare zero-shot and few-shot extraction on the same fixed test set. Report intent accuracy, slot precision/recall/F1, missing-slot detection, multi-intent accuracy and invalid JSON rate. Describe schema validation and one repair/re-prompt attempt.

## 3. Tools and ReAct
Document tool names, input schemas, ownership checks, confirmation gate, idempotency key and database effects. Show a trace: understand → plan → tool call → observation → next action → response. Compare with a single-step baseline on multi-step tests. Include failure and restart traces.

## 4. State and memory
Show state JSON across turns. Compare a fixed recent-turn window with a summary-plus-recent-turn strategy. Describe persistent customer-keyed memory, consent, update and forget. Show fresh process starts on different dates and prove forgotten facts are absent from all stores.

## 5. Model, cost and reliability
Compare at least two model IDs using the same test set. Report accuracy, p50/p95 latency, input/output tokens and cost. Measure an optimization (for example, intent routing to a smaller model or prompt compression). Estimate monthly cost from measured workload and stated daily volume.

## 6. V16 special challenge
Explain the 3,000-token ceiling including the 400-token response reserve. Report per-turn token counts by prompt component, what was trimmed, and the number of over-budget turns. Compare at least two trimming policies. Include a long-history edge case.

## 7. Evaluation and lessons
Summarize at least 30 fixed test cases from `test_plan.csv`. Report actual results from the unedited log. Include failure analysis and limitations.

## Appendices
Architecture/workflow diagrams, screenshots (confirmation, recovery, memory after restart), raw test summary, contribution matrix with commit links and video timestamps, AI-assistance disclosure.
