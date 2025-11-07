# LibreChat Braintrust Evaluation Guide

This project gathers LibreChat conversation history from MongoDB and uploads it to [Braintrust](https://www.braintrust.dev/) for automated evaluation. It is designed to run outside the LibreChat codebase, using read-only access to the database and the Braintrust Python SDK.

---

## Table of Contents
1. [Environment Overview](#environment-overview)
2. [Prerequisites](#prerequisites)
3. [Configuration](#configuration)
4. [Running the Evaluation](#running-the-evaluation)
5. [Scorers & Metrics](#scorers--metrics)
6. [Inspecting Outputs](#inspecting-outputs)
7. [Braintrust Dashboard](#braintrust-dashboard)
8. [Troubleshooting](#troubleshooting)
9. [Extending the Evaluation](#extending-the-evaluation)

---

## Environment Overview
- **Workspace:** `/Users/vaibhavee/project/librechat-evals`
- **Virtualenv:** `.venv` (Python 3.13)
- **Key Script:** `eval_librechat.py`
- **Data Source:** LibreChat MongoDB (`mongodb://localhost:27017/LibreChat`)
- **Braintrust Project ID:** `a80396c7-7010-4de1-b5dc-dd742c5f6fd0` (project name "LibreChat Python Eval")

MongoDB runs inside LibreChat's Docker stack. A `docker-compose.override.yaml` exposes the database to the host so this project can connect without modifying LibreChat itself.

---

## Prerequisites
1. LibreChat Docker stack running with MongoDB exposed on `27017`.
2. Python 3.13 + virtual environment at `.venv` with dependencies installed:
   ```bash
   pip install braintrust autoevals pymongo python-dotenv
   ```
3. Environment variables (stored in `.env`):
   ```env
   BRAINTRUST_API_KEY=<bt_xxx or sk_xxx>
   LIBRECHAT_MONGODB_URI=mongodb://localhost:27017/LibreChat
   ```
4. Braintrust project created in the dashboard (slug: `librechat-python-eval`).

---

## Configuration
- **MongoDB access:** Expose the LibreChat MongoDB port via `docker-compose.override.yaml` in the LibreChat repo:
  ```yaml
  services:
    mongodb:
      ports:
        - "27017:27017"
  ```
- **Environment variables:** Load them before each run:
  ```bash
  source .venv/bin/activate
  export $(grep -v '^#' .env | xargs)
  ```

---

## Running the Evaluation
1. Ensure MongoDB has conversation data (interact with LibreChat first).
2. From the workspace:
   ```bash
   cd /Users/vaibhavee/project/librechat-evals
   source .venv/bin/activate
   export $(grep -v '^#' .env | xargs)
   python -c "from eval_librechat import main; main()"
   ```
3. The script prints an experiment URL similar to:
   ```
   Experiment … is running at https://www.braintrust.dev/app/Vaibhavee's Org/p/LibreChat%20Python%20Eval/experiments/...
   ```
4. Follow the URL to inspect results in Braintrust.

`main()` does the following:
- Fetch latest LibreChat conversations via `fetch_examples()`.
- Reuse stored assistant responses (no new model calls).
- Log each prompt/output pair through Python's `logging` module.
- Upload the batch to Braintrust with multiple scores.

---

## Scorers & Metrics
| Scorer | Description | File Reference |
|--------|-------------|----------------|
| **Levenshtein** | String distance between assistant reply and expected text. | `@eval_librechat.py#62-116` |
| **keyword_coverage** | Fraction of keywords (`librechat`, `mongodb`, `evaluation`) present in the answer. Explanations appear in score metadata. | `@eval_librechat.py#72-84` |
| **completeness** | Heuristic for response length and structure (≥80 characters, bonus for bullets/newlines). | `@eval_librechat.py#86-111` |

Each scorer returns a `Score` with metadata for explanations that are displayed in the Braintrust UI.

---

## Inspecting Outputs
- `task_fn()` logs each sample:
  ```text
  [INFO] Eval sample | prompt: … | output: …
  ```
- To manually inspect examples:
  ```bash
  python - <<'PY'
  from eval_librechat import fetch_examples
  for ex in fetch_examples():
      print(ex["input"]["prompt"], "->", ex["assistant_response"])
  PY
  ```

---

## Braintrust Dashboard
- Project URL: `https://www.braintrust.dev/app/projects/librechat-python-eval`
- Experiment list: select the latest run to view inputs, outputs, and scores.
- Use BTQL to query runs, e.g.:
  ```sql
  SELECT input.prompt, scores.keyword_coverage.score
  FROM Experiment
  WHERE scores.completeness.score < 0.5;
  ```

---

## Troubleshooting
| Issue | Cause | Resolution |
|-------|-------|------------|
| `fetch_examples()` returns 0 | MongoDB not exposed or empty | Ensure override file is active; chat in LibreChat to generate data |
| Braintrust login error | API key missing | Confirm `BRAINTRUST_API_KEY` exported and valid |
| Eval fails with `KeyError: 'assistant_response'` | Missing assistant text in a conversation | Logging will highlight empty responses; filter them out or handle defaults |
| Custom scorer errors (`unexpected keyword`) | Incorrect arguments to `Score` | Use `metadata` for explanations, as shown in code |
| No project visible on dashboard | Project slug mismatch | Create project manually and use `project_id` in `Eval` |

---

## Extending the Evaluation
- Add LLM-as-a-judge scorers for subjective metrics (helpfulness, tone, etc.).
- Introduce semantic similarity or toxicity scorers using embeddings or external APIs.
- Parameterize keyword lists per prompt type (e.g., different domains/topics).
- Schedule recurring runs and compare experiments to measure regression or improvement.

---

Happy evaluating! Adjust the scorers and logging to match the qualities you care about most in LibreChat responses.
