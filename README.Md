# ServiceMate V16 — Conversational Library Assistant

**BITS Pilani | AIMLCZG521 — Conversational AI | Group Assignment 1**  
**Group:** 123  
**Variant:** V16 — Library Services with a Small Context Window

ServiceMate is an academic conversational AI prototype that supports library book search, reservation workflows and customer-fine enquiries. It demonstrates tool orchestration, structured request handling, conversation state, consent-based long-term memory, context-window management and reliability controls.

> **Prototype notice:** ServiceMate uses synthetic customer and library data. It is an academic prototype, not a production library management system.

## 1. Features

- Search books by title, author or keyword.
- Check book availability and customer fines.
- Execute multi-step workflows using a ReAct-style orchestration pattern.
- Request explicit customer confirmation before reservation.
- Validate tool inputs and prevent duplicate reservation requests through idempotency.
- Persist resumable workflow state.
- Maintain short-term conversation state in SQLite.
- Save, retrieve, update and forget long-term preferences with explicit consent.
- Enforce the V16 estimated 3,000-token context budget.
- Reserve 400 estimated tokens for the response and 400 for overhead.
- Cache read-only book-search and customer-fine lookups using a 30-second TTL.
- Include experiment scripts, automated tests and supporting evidence.

## 2. Architecture and project structure

| Component | Main files | Responsibility |
|---|---|---|
| User interface | `app.py` | Streamlit chat interface and customer interaction |
| Core application | `servicemate.py` | Database operations and deterministic baseline workflow |
| ReAct orchestration | `task3_react.py` | Multi-step execution, observation, adaptation and task recovery |
| Tool layer | `task3_tools.py` | Search, availability, fines and reservation operations |
| Intent handling | `validators.py`, `improved_parser.py` | Request parsing and validation |
| Context management | `context_manager.py` | Context-budget calculation and trimming |
| Memory management | `memory_manager.py` | Conversation state and consent-based preferences |
| Read cache | `read_cache.py` | TTL caching and invalidation |
| LLM integration | `llm_handler.py`, `groq_eval_client.py` | Optional model integrations and experiment clients |
| Structured output | `schemas/intent_schema.json` | Intent and request schema |
| Automated tests | `tests/` | Unit and workflow tests |
| Experiments | `experiments/` | Evaluation scripts, outputs and measurements |
| Documentation | `docs/` | Task-wise technical documentation |

The application retains a deterministic baseline for core library operations. The ReAct-style workflow handles dependent multi-step operations. Model-based request-understanding experiments are evaluated separately; model output does not independently authorize reservation writes.

## 3. Environment setup

**Prerequisites:** Python 3.10 or later.

### Windows PowerShell

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Install the project dependencies:

```powershell
pip install -r requirements.txt
```

Create a local environment file:

```powershell
Copy-Item .env.example .env
```

Configure only the credentials required for the experiment or integration being executed. For example, the Groq experiments require:

```dotenv
GROQ_API_KEY=your_groq_api_key
```

Other optional integrations may require their own provider credentials. Refer to `docs/provider_configuration.md` before enabling them.

**Security:** Never commit `.env`, API keys, access tokens or other secrets. Commit only the sanitized `.env.example`.

Provider-specific dependency files:

- `requirements-groq.txt`
-  

The complete `requirements.txt` is intended for the combined project environment.

## 4. Run the application

From the repository root:

```powershell
streamlit run app.py
```

Open the local URL printed by Streamlit.

Demo customer IDs include `C100` and `C200`. These are synthetic demonstration records.

### CLI examples

```powershell
python servicemate.py --message "Search The Alchemist" --customer C100

python servicemate.py --message "Check my fines" --customer C100
```

Use the Streamlit interface to demonstrate interactive clarification, availability checks and reservation confirmation.

Reservation operations must be performed through the application's confirmation workflow. Do not bypass the confirmation requirement when demonstrating a reservation.

## 5. Run automated tests

Run the complete test suite from the repository root:

```powershell
python -m unittest discover -s tests -v
```

Run focused task test suites:

```powershell
python -m unittest discover -s tests -p "test_task3.py" -v

python -m unittest discover -s tests -p "test_task4.py" -v

python -m unittest discover -s tests -p "*task6*.py" -v
```

Record the actual output from the final checkout. Historical test counts should not be treated as a substitute for a fresh test run.

Some model-evaluation experiments require valid API credentials and network access.

## 6. V16 — Small context-window implementation

The V16 implementation manages an estimated maximum context budget of 3,000 tokens.

The budget includes:

- System instructions and current user input.
- Conversation history.
- Relevant long-term memory.
- Tool results.
- 400 estimated tokens reserved for the response.
- 400 estimated tokens reserved for overhead.

The implementation is in `context_manager.py`. The baseline `servicemate.run_turn()` path invokes context fitting through `fit_context()`.

When the context exceeds the configured budget, lower-priority context is removed according to the implementation's trimming policy. The resulting budget report records the estimated size and removed sections.

**Measurement limitation:** Token counts use an approximate four-characters-per-token calculation. They are not exact counts from a model-specific tokenizer.

Reproduce the context stress test:

```powershell
python experiments/task6_context_stress.py
```

Reproduce the cache benchmark:

```powershell
python experiments/task6_cache_benchmark.py
```

## 7. Assignment tasks and documentation

| Assignment task | Documentation | Main evidence |
|---|---|---|
| Task 1 — Service design and architecture | `docs/task1.md` | Architecture, component mapping and lifecycle |
| Task 2 — Prompting and structured output | `docs/task2_prompting.md` | Groq prompt/model evaluation and validation |
| Task 3 — Tools and ReAct | `docs/task3_tools_react.md` | Baseline comparison, tool safety and recovery |
| Task 4 — State and memory | `docs/task4_state_memory.md` | Consent, persistence, update, retrieval and forget |
| Task 5 — Model optimisation and cost | `docs/task5_model_optimisation_cost.md` | Token comparison and monthly cost estimate |
| Task 6 — V16 challenge and improvement | `docs/task6_challenge_improvement.md` | Context stress test and cache benchmark |
| Task 7 — Report and evaluation | Consolidated technical report (PDF) | Quality evaluation, failure analysis and evidence appendices |

### Task 2 and Task 5 experiment interpretation

The primary Task 2 model/prompt evaluation uses Groq-hosted models. It contains 180 attempts across two models, three prompting conditions and 30 test cases.

Task 5 reuses the relevant Task 2 measurements for a modeled monthly cost comparison. It is not an independent production-traffic billing measurement.

The selected prompt optimisation compares the Qwen 3.8 27B V2 few-shot and V2 zero-shot conditions. The recorded modeled monthly cost reduction is 21.84%, while mean latency increased. Refer to `docs/task5_model_optimisation_cost.md` for assumptions, measurements and limitations.

Do not interpret offline parser measurements as live LLM evaluation results.

## 8. Reproducibility and evidence

- Execute commands from the repository root unless otherwise stated.
- Preserve experiment output files, timestamps and run identifiers.
- Keep raw logs and derived summaries distinguishable.
- Record the model ID, prompt version and generation settings for model experiments.
- Distinguish estimated token counts from provider-reported token usage.
- Report local SQLite benchmarks as local measurements, not production service-level guarantees.
- Do not combine measurements from different runs without explaining the methodology.
- Use synthetic customer and library data in demonstrations.
- Do not include API credentials, personal information or private customer data in screenshots or recordings.

## 9. Known limitations

- Customer IDs are synthetic demonstration identifiers, not production authentication.
- The application requires production-grade authentication and authorization before real customer deployment.
- Context token counts are estimates, not model-native tokenizer measurements.
- The read cache is process-local and resets when the application restarts.
- Model availability, pricing, latency and provider APIs can change.
- The Task 4 restart, update and forget screenshots demonstrate persistence on one calendar date. They do not establish memory continuity across three distinct calendar dates.
- Model evaluation and manual quality-review samples are bounded experiments, not statistically representative production benchmarks.

