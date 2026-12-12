# Operator guide

1. Copy `.env.example` to `.env`. Set a strong API key. To enable Claude, set an Anthropic API key and a model ID available to your account. Do not commit `.env`.
2. Start `python run.py` and open the browser UI.
3. Run a small crawl first from the API docs: `POST /ingestion/run` with `{"limit":20}` and the `x-api-key` header. Inspect `/ingestion/status` and `/docs` before requesting a full crawl.
4. Run `POST /ingestion/images/process` after setting the vision model. Pending images remain pending if no model key is configured. Descriptions are model-generated; inspect original screenshots before relying on them.
5. Enable daily sync only after verifying source policy and the initial crawl: `ENABLE_DAILY_INGESTION=1`. It runs at the configured UTC hour. Do not run multiple web workers with the in-process scheduler; use a dedicated scheduler/worker for deployment.
6. For Task 2, start the TypeScript service separately and use its `/draft` and `/review` endpoints. The review API simulates delivery and records audit history.
7. For Task 3, process Meeting A, approve that version, then use **Load approved baseline** before processing Meeting C with the same project ID. Compare the changes and approve the new version only after review.
8. Run `pytest -q` and `python scripts/run_eval.py`. Human-score the evaluation cases and compare at least two configured models before making quality claims.
