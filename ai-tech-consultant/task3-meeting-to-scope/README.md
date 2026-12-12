# Task 3 — Meeting to Scope

This independently runnable Python client calls the shared Knowledge Brain HTTP API. It has separate Transcript Analyst, Product Feasibility, Scope, Estimation, and Proposal stages in `app/meeting_agents.py`.

Run the shared API first (or use `python start_all.py`), set `KNOWLEDGE_BRAIN_URL` to its base URL, then from the repository root:

```bash
python task3-meeting-to-scope/cli.py data/meeting_A_website.txt --project website-search
```

The generated scope is a draft. Estimates are low-confidence planning allowances until a human engineer reviews the codebase. A follow-up should be compared against the approved baseline JSON, not an unapproved draft. Approval is stored by the API and is required before client delivery; this starter does not send proposals externally.
