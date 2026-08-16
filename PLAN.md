# PLAN

Support agent over the Caddy web server's documentation and closed-issue history.
Docs are the knowledge base; closed question-labelled issues are real user questions;
maintainer replies are the reference answers.

**Corpus:** `caddyserver/caddy` (Apache-2.0), chosen 2026-08-16 over SQLAlchemy and Pydantic
by measuring reply substance. See DECISIONS.md.

## Current position

All five slices are built. Everything that can be measured without a live model **is**
measured; everything that needs one is written, unit-tested against mocked transport, and
explicitly listed as unmeasured in RESULTS.md.

The single blocking dependency is an `ANTHROPIC_API_KEY`. With one, the commands under
"Unblocked by an API key" below produce the missing numbers without further code.

## Slices

### Slice 1 — Triage and routing — done, partly measured
- [x] Corpus: 678 raw issues → 314 usable pairs
- [x] Cheap tier: embeddings + logistic regression, temporal split
- [x] Cost-asymmetric gate tuned on validation, thresholds persisted to `models/gate.json`
- [x] Offline metrics with bootstrap CIs and Wilson intervals on the gate
- [x] `POST /tickets` (idempotent), `GET /tickets/{id}`, `GET /stats`, Postgres persistence
- [x] LLM tier written with native structured outputs into a Pydantic model
- [ ] **Unmeasured:** LLM-tier accuracy, cost per ticket vs LLM-on-everything

### Slice 2 — Retrieval — done and measured
- [x] Structure-aware chunking, dense baseline over pgvector
- [x] Failure taxonomy over the 58 baseline misses, by rule
- [x] Lexical arm added because 41% of misses were identifier failures
- [x] Paired bootstrap: +0.073 Recall@5, below the 0.125 MDD, reported as unestablished
- [x] Stopped, because further changes are not measurable at n=124

### Slice 3 — Tools and the agent loop — built, unmeasured
- [x] Four tools with native function calling and strict schemas
- [x] Loop bounded by tool calls, wall clock and cost; every exit escalates
- [x] Explicit handling of timeout, malformed arguments, unknown tool, empty results
- [x] Tests for the empty-result-must-not-hallucinate case and every failure mode
- [ ] **Unmeasured:** end-to-end task success, tool-selection accuracy, cost per resolution

### Slice 4 — Production hardening — done, partly measured
- [x] SSE streaming of stage progress
- [x] PII redaction before logging or sending; 45/45 adversarial, 0 false positives on 750 chunks
- [x] Denylist split into never-correct and documented-but-risky, both measured against the docs
- [x] Prompt-injection detection plus untrusted-content fencing
- [x] Per-request and daily budget caps; `GET /health` reports spend against the cap
- [x] Graceful degradation on 429 and 5xx, tested
- [x] Prompt git revision recorded on every decision
- [ ] **Unmeasured:** p50/p95 latency by stage, end-to-end injection resistance

### Slice 5 — Evaluation harness and CI gate — done, partly measured
- [x] Scoring format fixed: 3-point ordinal, quadratic-weighted kappa
- [x] Label-set size derived by simulation (150 recommended, 50 overlap)
- [x] Resumable labelling CLI writing JSONL
- [x] Paired bootstrap and permutation test with inline MDD calculation
- [x] CI gate on a fixed set with an offline-derived threshold
- [x] Demonstrated blocking a degraded pull request (Recall@5 0.4355 → 0.1532, exit 1)
- [ ] **Blocked on hand labels:** judge–human agreement against the human ceiling
- [ ] **Unmeasured:** position-bias probe

## Unblocked by an API key

```bash
export ANTHROPIC_API_KEY=...
uv run uvicorn support_agent.api:app          # LLM tier live; /stats then reports real cost
uv run python scripts/label.py --labeller <name>   # then judge agreement becomes computable
```

Estimated cost of a full evaluation pass over the 314-pair corpus at Opus 5 list prices,
assuming ~4k input and ~500 output tokens per resolution: roughly **$10**. That is above the
$5 threshold in the brief and should be confirmed before running.

## Not in this project

No MCP server, no Kubernetes, no distributed training, no message queue, no provider
abstraction layer, no separate vector database, no caching layer.
