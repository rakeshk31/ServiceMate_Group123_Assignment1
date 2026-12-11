# Provider configuration and repository cleanup policy

ServiceMate currently contains more than one provider integration because the assignment work used different providers for distinct purposes. These integrations are not interchangeable and should not be removed merely because Task 2's experiments use Groq.

| Provider | Current role | Main files | Environment variable |
|---|---|---|---|
| Groq | Task 2 primary prompt/model evaluation and Task 2(d) temperature experiment | `task2_prompt_eval.py`, `groq_eval_client.py`, `experiments/task2d_generation_settings.py` | `GROQ_API_KEY` |
| Gemini | Optional ServiceMate LLM-understanding adapter and recovery integration | `llm_handler.py`, `gemini_smoke_test.py`, `task2_prompt_eval_gemini_backup.py` | `GEMINI_API_KEY` |
| OpenAI | Separate Task 5 model comparison/cost experiment | `task5_model_eval.py`, `experiments/task5_model_comparison.py` | `OPENAI_API_KEY` |

## Cleanup decisions

1. Keep provider-specific integrations isolated. Do not mix provider SDK calls into the deterministic business/tool layer.
2. Do not delete Gemini or OpenAI code before verifying whether the relevant assignment task still uses it. Task 5 currently imports the OpenAI SDK; `llm_handler.py` currently imports the Gemini SDK.
3. Keep `task2_prompt_eval_gemini_backup.py` as a clearly labelled historical backup; it is not the active Task 2 runner. The active Task 2 runner is `task2_prompt_eval.py` and uses Groq.
4. Keep `.env` local only. Commit/share `.env.example`, never real API keys. Rotate any key previously exposed in a notebook, terminal recording or repository history.
5. `requirements.txt` remains the complete environment for reproducing all current project tasks. Optional provider-specific requirement files are supplied to make the dependency roles clear; they do not replace the full requirements file for the all-task environment.
6. Before submission, remove local `.venv`, caches, temporary exports and machine-specific secrets from the ZIP. Retain source code, test cases, experiment scripts, raw evidence logs and generated result summaries.

## Provider-specific dependencies

- `requirements-core.txt`: core application, validation, Streamlit and environment loading.
- `requirements-groq.txt`: Groq SDK.
- `requirements-gemini.txt`: Google GenAI SDK.
- `requirements-openai.txt`: OpenAI SDK.
- `requirements.txt`: complete combined environment for all tasks.

The app's default `servicemate.py` path remains deterministic; the optional Gemini adapter is separate. Task 2's measured Groq evaluation results do not imply that the live Streamlit application is currently routed through Groq.
