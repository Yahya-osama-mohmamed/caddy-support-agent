# Caddy support agent

A support agent for the [Caddy](https://caddyserver.com) web server. Its documentation is the
knowledge base, its closed GitHub issues are real user questions, and maintainer replies are
the reference answers — so the evaluation ground truth is written by people who were not
trying to make this system look good.

Every number below was produced by code in this repository. [RESULTS.md](RESULTS.md) has the
commands and the caveats; [DECISIONS.md](DECISIONS.md) has the reasoning.

> **Read this first.** No Anthropic API key was available on the machine this was built on.
> Everything that needs a live model — the LLM triage tier, the agent loop, the LLM judge — is
> written and unit-tested against mocked transport but **unmeasured**. There are no
> cost-per-ticket, end-to-end-resolution or judge-agreement numbers here, because inventing
> them was the one thing not on the table. What *is* measured is measured properly.

---

## What it does

```
ticket ─► urgency rules ─► cheap tier ─► LLM tier ─► human
          (security,       (embeddings   (structured   (escalate)
           data loss)       + logreg)     outputs)
```

`POST /tickets` returns a category, priority, extracted fields and one of `auto_handle`,
`route` or `escalate`, and is idempotent on a client request ID. `GET /stats` reports tier and
action distribution, cost per ticket against an LLM-on-everything counterfactual, and p50/p95
latency. `GET /answer` streams an answer over SSE, grounded in retrieved documentation.

One Postgres holds the tickets, the document vectors and the full-text index. There is no
separate vector database, no provider abstraction, and no framework between the code and the
Anthropic SDK.

---

## The results worth arguing about

### The cascade keeps 29.3% of tickets away from an LLM

Held-out split of 409 tickets, split by date rather than randomly:

| tier | share | n | precision (Wilson 95%) |
|---|---|---|---|
| auto_handle | 6.4% | 26 | 0.962 [0.811, 0.993] |
| route | 23.0% | 94 | 0.755 [0.659, 0.831] |
| escalate | 70.7% | 289 | — |

The auto-handle path is narrow on purpose. Its threshold was tuned against a stated cost ratio
— a wrong automated answer costs 10× an unnecessary escalation — so the gate would rather send
a ticket to a human than be confidently wrong. The 0.962 precision is on 26 tickets and the
interval says so.

Splitting by date exposed something a random split would have hidden: the class mix shifts
hard across the corpus, from 45% feature requests in the training period to 15% in the test
period. The classifier is evaluated against that shift rather than around it.

### The retrieval improvement is not statistically established, and the README says so

| configuration | Recall@5 | MRR |
|---|---|---|
| dense (baseline) | 0.363 [0.282, 0.452] | 0.241 |
| lexical alone | 0.290 [0.210, 0.379] | 0.152 |
| hybrid (RRF) | 0.435 [0.347, 0.524] | 0.289 |

Paired bootstrap over 124 queries: **+0.073 Recall@5 [−0.016, +0.161], p = 0.15**. The minimum
detectable difference at this evaluation-set size is 0.125. The improvement is below it.
Confirming it would take about 368 queries; there are 124.

Hybrid is kept — the direction is consistent on both metrics and on win/loss counts, and it
costs no new dependency because Postgres full-text search was already there — but it is
reported as unestablished, not as a win.

**Retrieval work stopped there.** Not because the failure analysis ran out of ideas, but
because nothing smaller than ~0.13 Recall@5 can be measured with 124 queries, and every
remaining failure category is smaller than that. Adding more unverifiable changes would have
produced a longer ablation table and no more knowledge.

### The lexical arm was chosen by evidence, not by convention

The dense baseline's 58 complete misses, categorised by rule:

| root cause | share |
|---|---|
| identifier present in query **and** target, but unranked | 41% |
| right page retrieved, wrong section | 28% |
| symptom-vs-concept topic mismatch | 26% |
| long diluted query | 5% |

The largest category is exact-identifier failure — directive names, option keys, error strings
— which is what BM25-style search fixes. That is why the lexical arm exists. After adding it,
misses fell 58 → 53.

### Guardrails measured against real content, not just against attacks

45/45 on an adversarial set (injection, PII, denylist, and negatives for each), and **0 false
positives across all 750 indexed documentation chunks**.

The second number is the one that mattered. The first version of the denylist also scored 100%
on attacks — and flagged 9 real documentation chunks, because Caddy documents `auto_https off`
and `tls_insecure_skip_verify`. Shipping it would have made the agent refuse to answer
questions the documentation answers. The denylist is now split into advice that is never
correct (hard block) and documented-but-risky settings (allowed, flagged so the answer carries
the trade-off).

This is a pass rate against a set written for this project. It is not a claim that the agent
resists prompt injection end to end — that needs a live model.

### The CI gate blocks a degraded pull request, and its limits are stated

Fixed 124-query set, Recall@5, threshold 0.09 derived as two standard errors of a proportion at
that size. Inverting the sort direction in `dense_search` — a plausible refactor bug — takes
Recall@5 from 0.4355 to 0.1532 and fails the build.

Two smaller degradations were tried first and **both passed** (−0.017 and −0.016). That is the
honest characterisation: this gate catches large regressions and is blind to subtle ones.
Making it sensitive to a 0.02 drop needs roughly an order of magnitude more evaluation queries.

---

## The corpus, and what was thrown away

678 closed issues labelled `question` → **314 usable question/answer pairs** (46%).

| dropped because | n |
|---|---|
| answer under 300 chars of explanatory content | 194 |
| filed before Caddy 2.0 changed the config syntax | 140 |
| question body under 80 chars | 24 |
| no maintainer reply at all | 5 |
| answer is a bare pointer ("fixed in #123") | 1 |

Two filters did most of the work. Pre-v2 issues describe syntax the current documentation no
longer contains, so keeping them would manufacture unanswerable questions. And Caddy
maintainers append a standing "please use the community forum" message that appeared in 27% of
answers and pushed 66 of them past the length bar on boilerplate alone — stripping it took the
corpus from a flattering 377 to an honest 314.

130 of the 314 have maintainer replies citing documentation URLs. Those became the retrieval
evaluation set: real question-to-documentation linkage, no relevance label generated by a
model.

---

## Bugs this project's own tooling caught

Worth listing because they are the argument for building the measurement first.

- **The evaluation set was keyed on database row IDs.** Reindexing reassigns them, so the
  first chunking experiment reported Recall@5 = 0.000 and looked like a catastrophic
  regression. Ground truth is now `(url, anchor)`, which survives a reindex.
- **The CI gate measured a different quantity from the reported metric.** It requested the top
  5 while the report requested the top 10, which shrinks the fusion candidate pool — 0.387
  against a reported 0.435. Both now measure the same thing.
- **Alembic silently dropped the full-text index.** Autogenerate cannot see functional indexes,
  so it emitted a DROP in the next migration, degrading lexical retrieval to a sequential scan.
- **A code comment claimed something untrue.** The bge query prefix was annotated as
  "measurably costs retrieval quality" if removed. Measured: Recall@5 unchanged. The comment
  now records the measurement.

---

## Running it

```bash
uv sync
```
```bash
uv run python scripts/db_up.py
```
```bash
uv run alembic upgrade head
```
```bash
GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_docs.py
```
```bash
uv run python scripts/index_docs.py
```
```bash
uv run pytest -q
```

### Data provenance

Caddy's documentation is **not vendored into this repository**. `caddyserver/website` declares
no licence, so redistributing 81 verbatim files from it here would not be appropriate.
`scripts/fetch_docs.py` fetches them instead, and by default refetches the exact commit
recorded in `data/docs/SOURCE.json` (`15ac087c`) rather than the branch head &mdash; following
the branch would make the retrieval baseline drift whenever Caddy edits a page, and the CI
gate would then fail on someone else's documentation change. Verified: refetching from the pin
reproduces 750 chunks and Recall@5 = 0.4355 exactly.

The evaluation corpus in `data/corpus/` **is** committed, because it is the ground truth every
number here is measured against and the results are not reproducible without it. It is a
filtered derivative of public issues from `caddyserver/caddy` (Apache-2.0), and every pair
carries the URL of the issue it came from.

Postgres comes from `pgserver` rather than Docker, because the machine this was built on has
no Docker daemon. It is a real Postgres with pgvector 0.6.2. CI uses the
`pgvector/pgvector:pg16` service image against the same migrations.

Set `ANTHROPIC_API_KEY` to enable the LLM tier and the agent loop. Without it, the cheap tier,
retrieval, and all guardrails still run — which is everything this README reports numbers for.

---

## Layout

```
src/support_agent/
  settings.py    all configuration, from the environment
  db.py          SQLAlchemy models; one Postgres for rows and vectors
  llm.py         the only module that talks to Anthropic; retry, timeout, cost
  chunking.py    heading-structure-aware document splitting
  retrieval.py   dense, lexical, and their reciprocal-rank fusion
  triage.py      the cascade: urgency rules, cheap tier, LLM tier
  tools.py       search_docs, search_issues, get_version_info, escalate_to_human
  agent.py       the bounded loop
  guards.py      redaction, denylist, injection detection
  api.py         FastAPI surface
scripts/         one-off scripts: fetch, build, train, evaluate, gate
prompts/         prompt text, in git, with its revision recorded in every trace
```

## Deliberately not here

No MCP server, no Kubernetes, no message queue, no provider abstraction layer, no separate
vector database, no caching layer. Nothing was slow enough to justify one, and
[DECISIONS.md](DECISIONS.md) is where that would have been recorded if it had been.
