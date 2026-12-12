# Capstone completion status

This status distinguishes implemented code from work that still requires the student's own credentials, human review, or external submission.

| Area | Status | Evidence / remaining action |
|---|---|---|
| Sitemap crawler and resumable ingestion | Implemented | Manifest, per-URL status, retries, bounded concurrency, delay and restart-safe records. A full live crawl has not been run in this build. |
| Article parsing and image understanding | Implemented, vision execution pending | Main article extraction, headings/lists/tables, image URLs and context; Claude Vision pipeline is optional and must be run with an available model. |
| Chunking, embeddings and retrieval | Implemented with optional dependency | Heading-friendly chunking, SQLite FTS5/keyword hybrid; ChromaDB + SentenceTransformers optional vector retrieval. |
| Grounded answers and citations | Implemented | Claude is used when configured; low-evidence questions create escalation. Without a configured model the local fallback is deliberately limited. |
| Daily incremental updates and deletion handling | Implemented, not live-verified | Opt-in scheduler, content hashes, changed-page replacement and removed-page deactivation. |
| API documentation and human escalation | Implemented | FastAPI OpenAPI docs, escalation queue, expert resolution and separate reviewed knowledge records. |
| 50 realistic emails | Complete | 50 synthetic examples across seven categories. |
| Classification and Knowledge Brain integration | Implemented | TypeScript client calls `/query`; failure returns an explicit service error. |
| Structured email drafts | Implemented | Category, risk, draft, sources and approval state. |
| Human review and feedback history | Implemented | Approve/edit/reject/escalate, audit history, feedback analysis and human-activated prompt versions. |
| 20-consecutive-approval rule | Implemented with safety restriction | Unchanged approvals are counted; high-risk categories never become eligible; no automatic sending is enabled. |
| Three meeting transcripts | Complete | Meetings A and B plus linked follow-up Meeting C. |
| Structured requirements and source references | Implemented | Requirement records include source character offsets and uncertainty status. |
| Product feasibility checks | Implemented | Feasibility stage queries the shared Knowledge Brain API when configured; insufficient evidence is flagged for human review. |
| Scope, estimates and proposal | Implemented | Scope, low/likely/high task estimates and proposal draft. Estimates are explicitly provisional, not a quote. |
| Follow-up change detection and approval | Implemented | Added/removed/modified/unchanged diff against approved baseline; stored versions and reviewer approval. |
| 20 evaluation cases per task | Complete as fixtures; smoke-run executed | 20 cases per task; 60 structurally usable fallback outputs; 12 Python tests pass. Human semantic scoring remains required. |
| Model comparison and measured model cost/latency | Pending | Requires a configured Anthropic model and a second model/configuration; do not invent scores. |
| README, DESIGN, EVALS and AI_LOG | Mostly complete | README, DESIGN and EVALS prepared. AI_LOG has a template; fill it with actual coding-assistant history and a real rejected suggestion. |
| One-command startup | Implemented | After dependency setup, `python start_all.py` launches the API/UI and TypeScript Inbox service. |
| Demo video including failure case | Script complete; recording pending | Use `docs/DEMO_SCRIPT.md`; record the first 30 seconds on camera and show a real failure. |
| Repository and live-review readiness | Local artifact complete; external submission pending | The ZIP is prepared. Create/push the GitHub repository, retain commit history, configure credentials locally and prepare to explain the architecture during live review. |

## Verification performed

- `python -m compileall -q app task3-meeting-to-scope scripts tests start_all.py`
- `pytest -q` — 12 tests passed.
- `python scripts/run_eval.py` — 60/60 structurally usable deterministic fallback outputs; semantic quality remains unscored.
- `tsc -p task2-inbox-agent` — TypeScript build passed.
- `python start_all.py` — API and TypeScript service started; health endpoints passed.
- Task 3 CLI processed Meeting A through the API.
- Meeting A vs Meeting C regression check detected an added brand filter, removed AI recommendations, and modified mobile behavior/release timing.

The live sitemap crawl, Claude calls, screenshot processing, vector model download, model comparison, and external email/proposal delivery were not executed. Email and proposal delivery are intentionally simulated/disabled.
