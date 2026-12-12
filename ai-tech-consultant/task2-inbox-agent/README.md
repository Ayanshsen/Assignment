# Task 2 — Inbox Agent (TypeScript)

A separate Node/TypeScript service. It calls the Knowledge Brain `/query` endpoint, persists the resulting draft through `/inbox/import`, and sends reviewer actions to `/inbox/review`. It does not access the SQLite database.

```bash
npm install
npm run build
KNOWLEDGE_BRAIN_URL=http://127.0.0.1:8000 npm start
```

The default port is `3001`. Endpoints: `GET /health`, `POST /draft` with `{"email":"..."}`, and `POST /review` with the `item_id` returned by `/draft` plus an action. It uses Node's built-in HTTP server and `fetch`; TypeScript is the only development dependency. Delivery remains simulated by the shared review service. Reviewer feedback is stored and analyzed by category; a human-approved prompt revision can be read through the shared API.
