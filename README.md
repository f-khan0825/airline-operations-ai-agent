# Airline Operations AI Agent — BaggageOps

An independent portfolio project demonstrating an end-to-end, human-in-the-loop
AI workflow for fictional airline baggage operations. An operator retrieves a case,
requests a policy-grounded recommendation, reviews the proposed task, and approves
or rejects it before any simulated execution.

This is a **fictional simulation**, not affiliated with United Airlines or any
other airline. All cases and policies are synthetic; no passenger data or
external airline systems are used.

## Capabilities

- **Agent orchestration:** OpenAI Responses API function calling forces read-only
  baggage-case lookup and policy retrieval.
- **Retrieval-augmented generation (RAG):** vector similarity ranks synthetic
  policies, retaining the relevant case-status policy for grounding.
- **Structured output validation:** verifies that cited policy IDs were retrieved
  and include the policy applicable to the selected case.
- **Human review:** a persisted state machine blocks pending or rejected proposals
  from execution and prevents duplicate task creation.
- **Auditability:** SQLite stores proposal creation, reviewer decisions and
  simulated task execution in chronological audit records.
- **Operator console:** responsive HTML/CSS/JavaScript interface with case search,
  approval queue, policy library and audit trail.
- **Automated validation:** pytest tests cover API contracts, mock AI responses,
  citation validation, approval guardrails, persistence and frontend assets.

## Architecture

```mermaid
flowchart TD
    UI["BaggageOps operator console"] --> API["FastAPI REST API"]
    API --> Agent["Agent orchestration"]
    Agent --> Model["OpenAI Responses API"]
    Agent --> Cases["Synthetic baggage cases"]
    Agent --> Retrieval["Semantic retrieval + cosine similarity"]
    Retrieval --> Embeddings["OpenAI Embeddings API"]
    Retrieval --> Policy["Illustrative policies"]
    Agent --> Validation["Structured output + citation validation"]
    Validation --> Pending["Pending proposal"]
    Pending --> Review{"Human review"}
    Review -->|Reject| Rejected["Rejected — no task"]
    Review -->|Approve| Approved["Approved"]
    Approved --> Execute["Execute simulated task"]
    Pending --> DB["SQLite audit and proposal store"]
    Rejected --> DB
    Approved --> DB
    Execute --> DB
```

**Stack:** Python 3.11, FastAPI, Pydantic, HTTPX, OpenAI Responses API,
OpenAI embeddings, SQLite, HTML/CSS/JavaScript, pytest and GitHub Actions.

## Run locally

Requires Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/configure_api_key.py
python -m uvicorn app.main:app --reload
```

The setup script securely prompts for a project-restricted OpenAI API key and
creates a local, owner-only `.env` file. API credits and Responses/Embeddings
permissions are required for live analysis. No API key is required to run tests
or explore the case and policy views. Never commit or share your API key.

- Operator console: http://127.0.0.1:8000/
- Interactive API docs: http://127.0.0.1:8000/docs

## Try the end-to-end workflow

1. Select `BAG-1001` (a fictional delayed baggage case).
2. Select **Analyze case** to create a grounded recommendation.
3. Review the recommendation, citations and fixed simulated task.
4. Approve or reject the proposal. Pending and rejected proposals cannot execute.
5. After approval, select **Execute simulated task**.
6. Confirm the audit trail records recommendation creation, approval and execution.

The AI recommends an action, but it cannot directly execute tools that mutate the
workflow. The application selects a local task from a fixed allowlist based on
the case status, and only executes it after an explicit approval decision.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /health | Service health |
| GET | /cases | List cases; optional status filter |
| GET | /cases/{case_id} | Retrieve one case |
| GET | /policies | List policies; optional category filter |
| GET | /policies/{policy_id} | Retrieve one policy |
| POST | /agent/analyze | Generate a grounded recommendation and pending proposal |
| GET | /proposals | List persisted proposals; optional status filter |
| GET | /proposals/{proposal_id} | Review one proposal |
| POST | /proposals/{proposal_id}/decision | Approve or reject a pending proposal |
| POST | /proposals/{proposal_id}/execute | Create a simulated task after approval |
| GET | /proposals/{proposal_id}/audit | Retrieve audit events |

```bash
curl -X POST http://127.0.0.1:8000/agent/analyze \
  -H 'Content-Type: application/json' \
  -d '{"case_id":"BAG-1001","question":"What should we do next?"}'
```

## Tests and CI

```bash
python -m pytest -q
node --check app/static/app.js  # Optional; requires Node.js
```

The GitHub Actions workflow runs Python tests and JavaScript syntax validation
on pushes and pull requests to the main branch. Tests use a fake AI provider
and isolated temporary SQLite databases, requiring no API key or paid API calls.

## Configuration

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Project-restricted secret; set locally or as a server environment variable |
| `OPENAI_MODEL` | Override the default `gpt-6.1-terra` model |
| `AIRLINE_DB_PATH` | Override the local SQLite path (default: `state/operations.sqlite3`) |

Embeddings use `text-embedding-3-small`. Live analysis incurs API usage.
The local database and secret files are ignored by Git.

## Security and limitations

- Input data, model-generated output and user questions are treated as untrusted.
- Required tools and output validation enforce a bounded, read-only analysis workflow.
- Approval/execution transitions and audit records are performed within SQLite transactions.
- No real communications, compensation, delivery requests or airline systems are accessed.
- Reviewers and operators are unverified demo identities, not authenticated users.
- Citation validation verifies retrieved IDs, not the factual correctness of every
  generated sentence. Human review remains essential.
- This is a local prototype. Before exposing a live hosted version, add access
  control and usage safeguards to avoid unauthorized API usage. Azure deployment
  and production authentication are not yet implemented.

## Deployment preparation

See [Azure deployment instructions](DEPLOYMENT.md) for Linux App Service startup,
cloud persistence settings and access-control requirements. Live OpenAI requests
are disabled by default on Azure; enable them only after access is restricted.
