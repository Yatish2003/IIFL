# AI Content Assistant

A small full-stack app: paste text, get a concise summary and exactly three tags from Claude, then browse saved entries in SQLite.

## Run locally

### 1. Bedrock credentials

Copy the example env file and add your Bedrock token:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` and set:

```
AWS_BEARER_TOKEN_BEDROCK=your-bedrock-api-key
AWS_REGION=us-east-1
```

`AWS_BEARER_TOKEN_BEDROCK` is the Amazon Bedrock API / bearer token (you can also use `BEDROCK_API_KEY`). If you use IAM keys instead, set `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`.

You must have **Claude Haiku 4.5** enabled in Bedrock. This app uses the same call path as a working sibling project: **boto3 `converse`** in **us-east-1** with the US inference profile:

```
AWS_REGION=us-east-1
BEDROCK_MODEL_ID=us.anthropic.claude-haiku-4-5-20251001-v1:0
```

### 2. Backend

```bash
cd backend
python -m venv .venv
# Windows Git Bash / bash:
source .venv/Scripts/activate
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt
pytest
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

SQLite file: `backend/content_assistant.db` (created on first startup).

### 3. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints (usually `http://localhost:5173`). The Vite dev server proxies `/entries` to the API on port 8000.

---

### 1. Architecture

The React form `POST`s `{ text }` to FastAPI `/entries`. The backend validates length, then `llm.py` calls Claude Haiku 4.5 on **Amazon Bedrock** via boto3 `converse` with a strict-JSON prompt. The model reply is fence-stripped, `json.loads`'d, and checked for a non-empty summary plus exactly three tags (one retry on failure). A valid result is written to a SQLite file via SQLAlchemy and returned to the UI. `GET /entries` lists summaries/tags; `GET /entries/{id}` loads the original text for the detail view.

### 2. AI choice

Provider: Amazon Bedrock. Model: Claude Haiku 4.5 (`us.anthropic.claude-haiku-4-5-20251001-v1:0`) in `us-east-1`. Haiku is fast and cheap enough for summarization + three tags. We use boto3 `converse` (not the Anthropic InvokeModel wrapper) because that is the path that works for this model/account.

### 3. Reliability

Input is rejected with **400** if empty or over 8,000 characters, before any LLM call. The Bedrock client uses a **20s** timeout; timeouts surface as **504**. Invalid JSON (or the wrong tag shape) triggers **one** stricter retry; a second failure returns **502** and nothing is saved. The UI shows the API `detail` string instead of failing silently.

### 4. Privacy

The full pasted body is sent to Amazon Bedrock as the user message (plus a short system prompt). Nothing else is sent (no extra app metadata). In a financial-services setting, do not paste account numbers, PANs, SSNs, credentials, unmasked statements, or unpublished deal/client data. Prefer redaction, PrivateLink/VPC Bedrock, or a data-classification gate before any model call.

### 5. Production next steps

- Persist migrations (Alembic), connection pooling, and structured logging/request IDs.
- Rate-limit `/entries`, add a job queue for LLM calls, and cache identical inputs.
- Redact PII before the provider call and add a simple content-retention policy.

### 6. AI coding tools used

Built in **Vs Code** with the **Claude opus** assistant. The spec was implemented as written (stack, endpoints, parse/retry/timeout, UI states, README questions). Output was checked with `pytest` (parser unit tests plus API tests that mock the LLM) and by reviewing the request path from form → FastAPI → `llm.py` → SQLite.
