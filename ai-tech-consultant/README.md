# AI Tech Consultant — integrated capstone project

A runnable capstone implementation with one shared **Knowledge Brain API** and two downstream workflows: **Inbox Agent** and **Meeting to Scope**. The repository contains a FastAPI application, a separate TypeScript Inbox client, a Python Meeting-to-Scope client, sample data, evaluation cases, tests and a browser UI.

## Quick start

Requires Python 3.11+. From this directory:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Windows: copy .env.example .env
# Edit .env; set a strong KNOWLEDGE_API_KEY and optionally Anthropic credentials/model ID
cd task2-inbox-agent && npm install && cd ..
python start_all.py
```

Open `http://127.0.0.1:8000` for the three-screen UI, `http://127.0.0.1:3001/health` for the independent TypeScript Inbox service, or `/docs` for the API. Use `python run.py` if you want to start only the Python API/UI. The API starts locally with deterministic fallbacks if no Anthropic key is configured. Those fallbacks are for workflow testing, not evidence of LLM quality.

## Main API

- `GET /health` — service health
- `POST /query` — Knowledge Brain RAG query
- `POST /ingestion/run` — sitemap crawl; send `x-api-key`
- `GET /ingestion/status` — article/chunk counts and recent runs
- `POST /ingestion/images/process` — process pending screenshots with Claude Vision; send `x-api-key`
- `GET /escalations` and `POST /escalations/{id}/resolve` — human escalation queue and reviewed answers
- `POST /inbox/items`, `POST /inbox/import`, `GET /inbox/items`, `POST /inbox/review`, `GET /inbox/items/{id}/history`, `GET /inbox/stats`, `GET /inbox/feedback/analysis/{category}`, `POST /inbox/prompt-config` — inbox review and approval history
- `POST /scope/build`, `POST /scope/approve`, `GET /scope/{project_id}/approved`, `GET /scope/{project_id}/versions` — scope generation and version approval

Example:

```bash
curl -X POST http://127.0.0.1:8000/query -H 'Content-Type: application/json' -d '{"question":"How do I update a setting?"}'
```

## Data and optional capabilities

- Sitemap: `https://support.brilliantdirectories.com/support/sitemap.xml`
- SQLite stores articles, chunks, crawl manifest, screenshots, escalations, inbox audit events and scope versions.
- Retrieval combines keyword overlap and SQLite FTS5. Optional semantic retrieval uses ChromaDB as the vector store with SentenceTransformers embeddings; install both with `pip install -r requirements-embeddings.txt`. If those optional packages are unavailable, the service falls back to SQLite FTS/keyword retrieval. The first model run may download weights.
- Screenshot descriptions use the Anthropic vision API when `ANTHROPIC_API_KEY` is configured. Image descriptions are marked as model-generated and should be verified against the source image.
- Daily ingestion is opt-in: set `ENABLE_DAILY_INGESTION=1`. The scheduler runs at `INGESTION_HOUR_UTC` (default 02:00 UTC). For production, use a dedicated worker rather than a web-process scheduler.
- Inbox delivery is simulated; no external email is sent. Reviewer edits are analyzed by category and can inform human-approved, versioned prompt instructions. The 20 unchanged-approval counter is auditable, but autonomous sending remains disabled. High-risk categories never become autonomy eligible.
- Scope estimates are provisional planning allowances, not quotations. The proposal remains internal until a human approves it. No client delivery endpoint is provided.

## Separate downstream clients

Task 2's TypeScript client is in `task2-inbox-agent/`; it calls the Knowledge Brain HTTP API and never reads its database. Build/run with Node 20+: `cd task2-inbox-agent && npm install && npm run build && KNOWLEDGE_BRAIN_URL=http://127.0.0.1:8000 npm start`.

Task 3's independent Python client is in `task3-meeting-to-scope/`; run from the repository root: `python task3-meeting-to-scope/cli.py data/meeting_A_website.txt --project website-search`.

## Tests and evaluations

```bash
pytest -q
python scripts/run_eval.py
```

`data/evaluation_run.csv` records deterministic smoke outputs, latency and zero model cost for the fallback path. Its `quality` field is deliberately `not_scored`: expected-vs-actual human adjudication is still required. No model comparison or Claude cost/latency result is claimed until credentials and a second model/configuration are actually run on the frozen cases.

## Important limitations

This is a local capstone reference implementation, not a production deployment. Full-scale crawling needs an explicit crawl-policy review and load test. Semantic retrieval requires installing the optional embedding package and model. Vision analysis requires an Anthropic key and accessible image URLs. The UI uses a simple local reviewer identity; production needs authentication, role-based access, encryption, retention controls, and audit-log protection. Email delivery, proposal delivery, estimate calibration and external integrations are intentionally not automated.
