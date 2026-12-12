# API contracts

All request bodies are JSON. FastAPI also publishes interactive OpenAPI docs at `/docs`.

## Knowledge Brain

`POST /query`

```json
{"question":"How do I configure a feature?"}
```

Response fields: `answer`, `status` (`answered` or `needs_human`), `sources` (title, URL, relevance and optional image references), `needs_human`, and `escalation_id` when escalation is created. No confidence field is returned until calibrated.

`POST /ingestion/run` accepts `{"limit":20}` for a bounded test run or `{}` for a full sync. It requires `x-api-key` when `KNOWLEDGE_API_KEY` is configured. Full-sync deletion reconciliation is disabled for bounded runs.

`POST /escalations/{id}/resolve` accepts `{"answer":"...","expert":"...","source_url":null}`. The expert answer is stored as a separate knowledge chunk.

## Inbox Agent

Task 2 TypeScript endpoints: `POST /draft` with `{"email":"..."}` and `POST /review` with `{"item_id":"...","action":"approve|edit_and_approve|reject|escalate","final_reply":"...","reviewer":"...","reason":"..."}`. Review is idempotent for already approved items. Approved delivery is simulated, not sent externally.

Shared API persistence: `POST /inbox/import` stores a typed draft from the TypeScript client; `GET /inbox/items` returns the review queue; `GET /inbox/items/{item_id}/history` returns audit and feedback history; `GET /inbox/stats` returns category counters. `GET /inbox/feedback/analysis/{category}` measures reviewer edits and suggests a style change. A reviewer can activate a versioned instruction with `POST /inbox/prompt-config` using `{"category":"how_to","instruction":"Keep replies concise.","reviewer":"..."}`. `GET /inbox/prompt-config/{category}` returns the active version.

## Meeting to Scope

`POST /scope/build` accepts `{"transcript":"...","project_id":"...","baseline":null}`. `baseline` is an optional array of previously approved requirement records. The response includes requirements with source offsets, feasibility results, estimates, scope, proposal draft, change report, and a stored version number.

`POST /scope/approve` accepts `{"project_id":"...","version":1,"reviewer":"..."}`. `GET /scope/{project_id}/approved` returns the latest approved baseline; `GET /scope/{project_id}/versions` returns approval history. Approval does not send the proposal to the client.
