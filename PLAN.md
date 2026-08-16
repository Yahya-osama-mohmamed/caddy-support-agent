# PLAN

Support agent over the Caddy web server's documentation and closed-issue history.
Docs are the knowledge base; closed question-labelled issues are real user questions;
maintainer replies are the reference answers.

**Corpus:** `caddyserver/caddy` (Apache-2.0), chosen 2026-08-16 over SQLAlchemy and Pydantic.
See DECISIONS.md for why.

## Current position

Slice 1, at the first STOP: corpus report and repo skeleton are done, awaiting the
hand-check of `data/corpus/handcheck_sample.md` before any modelling starts.

## Slices

### Slice 1 — Triage and routing
`POST /tickets` → category, priority, extracted fields, action (auto_handle / route / escalate),
idempotent on a client request ID. `GET /tickets/{id}`. `GET /stats`.
The point is the cascade: cheap tier (embeddings + logistic regression) handles what it is
confident about, LLM tier sees only the uncertain remainder, anything below threshold or
matching an urgency rule goes to a human.

- [x] Corpus report — 314 usable Q/A pairs from 678 raw issues
- [x] Repo skeleton — uv, ruff, fetch + filter scripts
- [ ] **STOP** — awaiting hand-check of the 30-pair sample
- [ ] Cheap classifier + offline metrics
- [ ] **STOP** — awaiting review of classifier metrics
- [ ] LLM tier with structured outputs into a Pydantic model
- [ ] Cost-asymmetric threshold tuning against a stated cost ratio, persisted in config
- [ ] FastAPI endpoints, Postgres persistence, Alembic migration
- [ ] RESULTS.md: tier distribution, cost per ticket vs LLM-only, classification metrics
      with uncertainty intervals on a held-out split

### Slice 2 — Retrieval
Plain Python over pgvector. No LangChain, no LlamaIndex.
Baseline first (one document-structure-aware chunking strategy + dense retrieval), measure,
then categorise the twenty worst failures and let that analysis choose the next change.
One improvement at a time, each with a measured delta.
Retrieval eval set comes from real linkage: 130 kept pairs already carry maintainer-cited
`caddyserver.com/docs` URLs.

### Slice 3 — Tools and the agent loop
`search_docs`, `search_issues`, `get_version_info`, `escalate_to_human` (always available).
Bounded by max tool calls, wall-clock and cost; every limit ends the turn with a graceful
escalation. Tool-selection accuracy reported separately from answer quality.

### Slice 4 — Production hardening
SSE streaming, PII redaction before logging or sending, action denylist, prompt-injection
tests against retrieved content, budget caps, graceful degradation on 429/timeout, tracing
with the prompt file's git revision.

### Slice 5 — Evaluation harness and CI gate
Scoring format fixed first, agreement metric chosen to match. Hand-labelled eval set sized
from the interval needed on the agreement estimate. Resumable labelling CLI. Double-labelled
overlap for the human-human ceiling. Position-bias probe. Paired bootstrap for regression
detection, with the minimum-detectable-difference calculation inline. CI gate on a fixed
subset, demonstrated blocking a deliberately degraded PR.

## Not in this project

No MCP server, no Kubernetes, no distributed training, no message queue, no provider
abstraction layer, no separate vector database.
