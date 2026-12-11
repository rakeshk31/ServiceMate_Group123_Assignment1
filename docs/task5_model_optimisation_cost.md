# ServiceMate V16 — Task 5: Model Comparison, Prompt Optimisation and Cost Analysis

**Course:** AIMLCZG521 — Conversational AI  
**Assignment:** Group Assignment 1  
**Group:** 123  
**Variant:** V16 — Library Services

---

## 5(a) Model Comparison

### Objective

Evaluate two language models for ServiceMate's request-understanding workload and compare their structured-output quality, intent accuracy, entity extraction, clarification handling, latency, and token consumption.

The Task 5 model comparison reuses the controlled Groq evaluation conducted for Task 2. It is not an independent evaluation run.

### Experimental configuration

| Parameter | Configuration |
|---|---|
| Provider | Groq |
| Models | GPT-OSS 20B and Qwen 3.8 27B |
| Dataset | 30 fixed ServiceMate request-understanding cases |
| Temperature | 0 |
| Maximum completion tokens | 1,200 |
| Prompting conditions | V1 zero-shot, V2 zero-shot, V2 few-shot |
| Total primary attempts | 180 |
| Recovery calls | Excluded |

For a consistent direct model comparison, the results below use the V1 zero-shot condition for both models.

### Model comparison results

| Metric | GPT-OSS 20B | Qwen 3.8 27B |
|---|---:|---:|
| Valid outputs | 90.00% | 100.00% |
| Intent accuracy among valid outputs | 96.30% | 100.00% |
| Entity accuracy | 92.59% | 96.67% |
| Clarification accuracy | 81.48% | 96.67% |
| Mean latency | 1,297.75 ms | 687.61 ms |
| Total tokens across 30 cases | 24,041 | 15,840 |
| API errors | 1 | 0 |
| Validation errors | 2 | 0 |

### Interpretation

Qwen 3.8 27B achieved stronger results across the measured dimensions:

- Valid output rate increased from 90.00% to 100.00%.
- Intent accuracy among valid outputs increased from 96.30% to 100.00%.
- Entity accuracy increased from 92.59% to 96.67%.
- Clarification accuracy increased from 81.48% to 96.67%.
- Mean latency was lower in the evaluated run.
- Total token consumption was lower across the 30 test cases.

Qwen 3.8 27B is therefore the preferred candidate for the evaluated request-understanding workload.

This conclusion is limited to the fixed 30-case dataset and the measured configuration. It does not establish universal model superiority or production-level reliability.

### Additional prompt observation

GPT-OSS 20B achieved 93.33% valid outputs and 100% intent accuracy among valid outputs under the V2 zero-shot condition. This indicates that prompt design also influenced the measured results.

---

## 5(b) Prompt Optimisation

### Optimisation objective

Reduce prompt-token consumption without reducing the measured quality of structured request understanding.

The experiment compares two prompting conditions using Qwen 3.8 27B and the same V2 prompt version:

- **Before optimisation:** V2 few-shot prompting with two examples.
- **After optimisation:** V2 zero-shot prompting without the two examples.

The zero-shot configuration retains the core role instructions, service boundaries, and structured JSON output contract while reducing repeated prompt content.

### Measured results

| Metric | Before: Few-shot | After: Zero-shot |
|---|---:|---:|
| Valid output rate | 100.00% | 100.00% |
| Intent accuracy | 100.00% | 100.00% |
| Entity accuracy | 96.67% | 96.67% |
| Clarification accuracy | 100.00% | 100.00% |
| Mean latency | 907.30 ms | 1,432.73 ms |
| Input tokens | 27,117 | 17,607 |
| Output tokens | 2,964 | 3,034 |
| Total tokens | 30,081 | 20,641 |

### Token reduction

The percentage reduction in total tokens is:

\[
\frac{30,081-20,641}{30,081}\times100
=31.38\%
\]

The percentage reduction in input tokens is:

\[
\frac{27,117-17,607}{27,117}\times100
=35.07\%
\]

The zero-shot prompt reduced total token consumption by 31.38% while preserving all measured quality scores on the 30-case dataset.

### Performance trade-off

Mean latency increased from 907.30 ms to 1,432.73 ms in the zero-shot run.

| Evaluation dimension | Result |
|---|---|
| Prompt-token consumption | Improved |
| Measured output quality | Maintained |
| Projected inference cost | Reduced |
| Observed mean latency | Increased |

The measured improvement is therefore a prompt-token and cost optimisation. It is not a latency optimisation.

---

## 5(c) Monthly Inference Cost Estimation

### Workload assumptions

| Parameter | Assumption |
|---|---:|
| Requests per day | 100 |
| Days per month | 30 |
| Monthly requests | 3,000 |
| Model calls per request | 1 |
| Currency | USD |

The monthly projection uses average input and output token consumption measured in the 30-case Qwen V2 experiments, scaled to 3,000 monthly requests.

### Pricing assumptions

The cost estimator uses these configured Groq rates:

| Token type | Price per million tokens |
|---|---:|
| Input | $0.80 |
| Output | $4.00 |

These are the pricing assumptions used by the experiment's cost estimator.

### Cost formula

\[
\text{Monthly Cost} =
\frac{
(\text{Input Tokens}\times\text{Input Rate})+
(\text{Output Tokens}\times\text{Output Rate})
}{1,000,000}
\]

### Before optimisation — Few-shot

| Metric | Value |
|---|---:|
| Average input tokens per request | 903.90 |
| Average output tokens per request | 98.80 |
| Monthly input tokens | 2,711,700 |
| Monthly output tokens | 296,400 |
| Monthly input cost | $2.16936 |
| Monthly output cost | $1.18560 |
| **Total monthly cost** | **$3.35496** |

### After optimisation — Zero-shot

| Metric | Value |
|---|---:|
| Average input tokens per request | 586.90 |
| Average output tokens per request | 101.13 |
| Monthly input tokens | 1,760,700 |
| Monthly output tokens | 303,400 |
| Monthly input cost | $1.40856 |
| Monthly output cost | $1.21360 |
| **Total monthly cost** | **$2.62216** |

### Monthly cost comparison

<escape>```</escape>
Before optimisation:  $3.35496
After optimisation:   $2.62216
Monthly savings:      $0.73280
Percentage savings:   21.84%
<escape>```</escape>

The projected monthly inference cost decreases by 21.84% under the stated workload and pricing assumptions.

The percentage reduction in monthly cost differs from the token reduction because input and output tokens have different assumed prices, and output-token consumption increased slightly in the zero-shot experiment.

---

## Offline Parser Improvement — Supporting Evidence

A separate offline experiment compared the baseline and improved deterministic rule-based parsers using the same 30-case dataset.

| Metric | Baseline parser | Improved parser |
|---|---:|---:|
| Correct predictions | 19/30 | 30/30 |
| Incorrect predictions | 11/30 | 0/30 |
| Accuracy | 63.33% | 100.00% |

The accuracy improvement is:

\[
100.00\%-63.33\%=36.67
\]

This represents an improvement of 36.67 percentage points.

This experiment measures deterministic parser improvement. It is separate from the LLM comparison and is not included in the monthly inference-cost calculation.

---

## Evidence and Reproducibility

| Evidence file | Purpose |
|---|---|
| `experiments/task2/groq_task2_summary_servicemate_task2_groq_20261210.json` | Consolidated model evaluation results. |
| `experiments/task2/groq_task2_results_servicemate_task2_groq_20261210.csv` | Per-case evaluation results. |
| `experiments/task2/groq_task2_calls_servicemate_task2_groq_20261210.jsonl` | Individual model-call evidence. |
| `experiments/task5_offline_parser_results.json` | Baseline and improved rule-based parser comparison. |
| `experiments/task5_cost_estimator.py` | Monthly cost calculation. |
| `experiments/task5_monthly_cost_estimate.json` | Generated monthly cost projection. |
| `experiments/task5_test_cases.csv` | Fixed 30-case evaluation dataset. |

---

## Limitations and Reliability Considerations

1. The model evaluation uses a fixed dataset of 30 cases. The results may not generalise to all customer requests.
2. Intent accuracy among valid outputs excludes invalid responses. Valid-output rate must therefore be considered alongside accuracy.
3. API, parsing, and validation errors affect the overall reliability of structured model output.
4. Latency depends on provider load, network conditions, and API queueing.
5. The experiments measure request understanding, not end-to-end search, reservation execution, or fine calculation.
6. The monthly estimate assumes one model call per request.
7. Retries, tool calls, application hosting, taxes, and currency conversion are excluded from the cost projection.
8. The projected cost is an estimate based on the configured token rates and workload assumptions, not a guaranteed invoice.

---

## Task 5 Summary

The controlled evaluation identified Qwen 3.8 27B as the stronger candidate for the tested ServiceMate request-understanding workload.

Removing few-shot examples from the Qwen V2 prompt reduced total token consumption by 31.38% while preserving the measured quality scores. Under the assumed workload of 3,000 requests per month, the projected inference cost decreased from $3.35496 to $2.62216, representing a 21.84% reduction.

The zero-shot experiment had higher observed mean latency, so the optimisation should be understood as a reduction in prompt-token consumption and projected cost rather than an improvement in response speed.

The results demonstrate how model selection, prompt design, token consumption, and pricing assumptions jointly influence the operating cost of a conversational AI application.

---

## Assignment Requirement Mapping

| Task 5 requirement | Document section |
|---|---|
| Model comparison | Section 5(a) |
| Prompt optimisation and measured impact | Section 5(b) |
| Monthly inference cost calculation | Section 5(c) |
| Supporting parser experiment | Offline Parser Improvement |