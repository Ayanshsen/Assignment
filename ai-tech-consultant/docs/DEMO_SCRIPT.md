# 9-minute capstone demo script

**0:00–0:30 — Introduction (show presenter on camera).** Explain the three customer-service bottlenecks and the shared Knowledge Brain.

**0:30–2:45 — Knowledge Brain.** Show ingestion status, ask a question with an indexed source, point out citation URLs, then ask an unsupported question and show the human escalation. Explain daily ingestion is opt-in and screenshot analysis requires a configured Anthropic key.

**2:45–4:45 — Inbox Agent.** Paste one how-to email and one refund/complaint email. Show category/risk, retrieved sources, generated draft and human review. Edit a draft, reject another, show the audit events and category counter. Explain the 20 unchanged approvals are only an eligibility signal; sending is disabled and simulated.

**4:45–7:30 — Meeting to Scope.** Upload/paste Meeting A. Show evidence spans, requirements, feasibility state, low/likely/high effort and proposal draft. Approve the baseline version. Then process Meeting C against the approved baseline and show added/modified/removed items and out-of-scope flags. Never represent the illustrative hours as a quote.

**7:30–8:30 — Evaluation.** Run `python scripts/run_eval.py`, show all 60 fixture rows and explain smoke pass is not semantic accuracy. Show which model comparisons and human scoring remain pending.

**8:30–9:00 — Failure and next steps.** Disable or stop the Knowledge Brain and show Inbox fails closed with a visible service error. Summarize limitations and the next steps.
