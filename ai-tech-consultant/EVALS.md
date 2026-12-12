# Evaluation plan and current evidence

## Dataset coverage

The repository contains 20 cases for each task in `data/knowledge_eval_20.csv`, `data/inbox_eval_20.csv`, and `data/scope_eval_20.csv`, plus 50 synthetic customer emails and three role-play meeting transcripts. These are test fixtures, not proof of accuracy. The 20 cases per task must be human-scored against expected outcomes; screenshot-only cases require a populated screenshot corpus and vision model.

## Reproducible local smoke run

Run:

```bash
python scripts/run_eval.py
```

The script invokes the local deterministic fallback for each CSV row and writes `data/evaluation_run.csv`. It records runtime latency and a zero API cost for this no-model path. `passed_smoke` means only that a workflow returned a structurally usable output; it is not semantic correctness. The `quality` column is `not_scored` intentionally. The run output must be regenerated in the environment where the project is assessed; no unexecuted scores are claimed here.

## Required model comparison

Compare at least two Claude model versions/configurations on exactly the same frozen 20+ cases per task. Keep prompts and generation settings constant. Record exact model IDs, prompt versions, token usage, actual API price schedule, median and p95 latency, reliability, retry rate, quality adjudication, citation support, unsafe outputs and failures. If comparing Claude against another family, retain the assignment's Claude-at-the-centre requirement and explain the reason for the comparison. No Claude-versus-Claude measurements are included because no credentials/model execution were available when this artifact was prepared.

## Task metrics

- Knowledge: retrieval hit rate, factual correctness, citation precision, abstention precision/recall, image question success, freshness/deletion correctness, crawl success/resume rate.
- Inbox: category accuracy, evidence support, edit rate, approval/rejection rate, unsafe commitment rate, escalation recall, 20-count audit correctness.
- Scope: requirement extraction/coverage, source traceability, feasibility classification, estimate error against engineer-reviewed references, change-detection precision/recall, approval enforcement.

## Evaluation record schema

`data/evaluation_run.csv` contains task, case ID, model label, expected, actual, quality, latency, cost, smoke pass and failure reason. Replace `not_scored` with reviewer-adjudicated scores; retain failed examples. A model-selection decision is not complete until quality, cost and speed have been measured on the same inputs.

## Current measured smoke run (2026-12-12)

Executed locally with the deterministic fallback, Python 3.13.5, and the bundled CSVs:

| Task | Cases | Structurally usable outputs | Median latency | p95 latency |
|---|---:|---:|---:|---:|
| Knowledge | 20 | 20/20 | 1.40 ms | 1.65 ms |
| Inbox | 20 | 20/20 | 1.40 ms | 1.59 ms |
| Scope | 20 | 20/20 | 1.40 ms | 1.59 ms |
| Total | 60 | 60/60 | — | — |

These very short timings measure local deterministic Python functions only. Model calls were not made; API cost was $0 for this fallback run. `passed_smoke` checks only that a workflow returned a structurally usable output. It does not establish factual correctness, citation quality, classification accuracy or estimation accuracy. The raw rows are in `data/evaluation_run.csv` and should be regenerated in the assessment environment.

## Current status

- Fixture coverage: 20 rows per task included; 50 email examples and 3 meeting transcripts included.
- Deterministic smoke execution: 60/60 structurally usable outputs in the recorded local run; twelve automated Python tests pass; the TypeScript client compiles with `tsc -p .` and its `/draft` → `/review` HTTP flow was smoke-tested against the local API.
- Semantic quality: pending human review.
- Claude model comparison and API cost: pending valid API credentials and second candidate configuration.
- Screenshot-only QA: vision processing is implemented but execution against the live article corpus is pending a configured vision model.
- Estimate error: pending independent engineering reference estimates.

Do not present smoke-pass rate as model accuracy.
