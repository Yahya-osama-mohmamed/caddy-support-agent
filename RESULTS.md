# RESULTS

Every number here came from code that ran in this repository. Where something was sampled
rather than measured in full, the sample size is stated. Where something did not run, it says
so and why.

**Environment for every measurement below:** Python 3.12.11 (uv 0.8.22), Windows 11,
CPU-only PyTorch, embeddings from `BAAI/bge-small-en-v1.5`, Postgres with pgvector 0.6.2
provided by `pgserver`. Dates 2026-08-16.

---

## What did not run, and why

**No Anthropic API key was available on this machine, and no Docker daemon.** Everything that
requires a live model is therefore written, unit-tested against mocked transport, and
unmeasured. Specifically absent from this file:

| Not measured | Needs |
|---|---|
| LLM-tier classification accuracy | An API key |
| Cost per ticket, and cost against LLM-on-everything | An API key |
| End-to-end resolution quality, tool-selection accuracy, tool calls per resolution | An API key |
| Judge–human agreement against the human ceiling | An API key **and** hand labels |
| Position-bias probe | An API key |
| p50/p95 latency by stage | An API key |
| `docker-compose.yml` | A Docker daemon — never executed here |

The cost-per-ticket figure the cascade exists to produce is therefore **not reported**. What
is reported instead is the fraction of tickets that never reach the LLM tier, which is the
part that could be measured. `GET /stats` computes the cost figures at runtime from persisted
per-ticket token counts; it has never been run against real traffic.

The judge-agreement work is blocked on hand labels that were not collected. `scripts/label.py`
exists and is resumable; `data/labels/` is empty.

---

## Corpus

```bash
GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_issues.py
```
```bash
uv run python scripts/build_corpus.py
```

678 closed issues labelled `question :grey_question:` from `caddyserver/caddy`, matching the
API's own count exactly. 0 pull requests returned by the label filter.

| stage | count |
|---|---|
| raw closed question-labelled issues | 678 |
| dropped — answer under 300 chars of explanatory content | 194 |
| dropped — created before Caddy 2.0 GA (2020-05-04) | 140 |
| dropped — question body under 80 chars | 24 |
| dropped — no maintainer reply at all | 5 |
| dropped — answer is a bare pointer ("fixed in #123") | 1 |
| **kept** | **314** (46% of raw) |

Composition: years 2020–2026 with no single year above 20%; reference answer median 586
chars (mean 813, max 5,029) after quote and boilerplate stripping; question median 787 chars;
authors mholt (119), francislavoie (110), mohammed90 (78); closed as `completed` 174,
`not_planned` 140.

**130 of the 314** have a maintainer reply citing a `caddyserver.com/docs` URL. These seed the
retrieval evaluation set.

### Candidate survey that chose Caddy

GitHub REST API, 2026-08-16. Answer-substance probe is a **sample of the 20 most recent
question-labelled closed issues per repo**, so it reflects current maintainer behaviour, not
full history.

| repo | licence | closed + question label | substantive reply (≥400 chars) |
|---|---|---|---|
| caddyserver/caddy | Apache-2.0 | 678 | **90%** |
| sqlalchemy/sqlalchemy | MIT | 663 | 70% |
| pydantic/pydantic | MIT | 634 | 50% |
| astral-sh/uv | Apache-2.0 | 1,760 | 25% |

---

## Slice 1 — Triage cascade

```bash
uv run python scripts/build_triage_dataset.py
```
```bash
uv run python scripts/train_triage.py
```

2,043 issues carrying exactly one of Caddy's four kind labels. **Split temporally** (60/20/20
by creation date), not randomly.

The split immediately showed why that matters — the class mix shifts hard over the corpus:

| split | n | period | feature | question | bug | documentation |
|---|---|---|---|---|---|---|
| train | 1,225 | 2015-04 → 2021-10 | 45% | 23% | 26% | 5% |
| val | 409 | 2021-10 → 2023-07 | 24% | 45% | 29% | 2% |
| test | 409 | 2023-07 → 2026-08 | 15% | 48% | 36% | 2% |

A random split would have hidden this and reported a flattering number.

### Held-out classification (n=409, 2,000-resample bootstrap CIs)

| model | accuracy | macro-F1 |
|---|---|---|
| embeddings + logistic regression | 0.592 [0.543, 0.641] | 0.458 [0.420, 0.495] |
| TF-IDF + logistic regression | 0.587 [0.540, 0.633] | 0.439 [0.402, 0.474] |
| majority class | 0.479 [0.433, 0.526] | 0.162 [0.150, 0.173] |

**The embedding model does not clearly beat TF-IDF on this task** — the intervals overlap
almost entirely. It is kept because retrieval needs it regardless, not because it earned its
place here.

Per class: bug P0.60 R0.76 F0.67 (n=146) · feature P0.49 R0.80 F0.61 (n=60) · question P0.77
R0.42 F0.55 (n=196) · **documentation P0.00 R0.00 F0.00 (n=7)**.

`documentation` is not evaluable at n=7. It is retained in training and its test metric is
reported as uninformative rather than quietly dropped.

### The cascade gate

Two thresholds, tuned on validation against stated cost ratios (see DECISIONS.md): a wrong
auto-handle costs 10× an escalation, a wrong route costs 3×.

| tier | share of test tickets | n | precision (Wilson 95%) |
|---|---|---|---|
| auto_handle | 6.4% | 26 | **0.962 [0.811, 0.993]** |
| route | 23.0% | 94 | 0.755 [0.659, 0.831] |
| escalate | 70.7% | 289 | — |

**29.3% of tickets are decided without an LLM call.** The auto-handle path is deliberately
narrow: at a 10:1 cost ratio the gate would rather escalate than be wrong, which is what the
0.962 precision on 26 tickets shows. The interval on that precision is wide because 26 is a
small number, and it is reported as such.

---

## Slice 2 — Retrieval

```bash
GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_docs.py
uv run python scripts/index_docs.py
uv run python scripts/build_retrieval_evalset.py
uv run python scripts/eval_retrieval.py --config hybrid
```

750 chunks from 81 markdown files at `caddyserver/website@15ac087c`, chunked on heading
structure. Evaluation set: **124 queries** built from maintainer-cited documentation URLs —
no relevance label was produced by a model. 67 are section-level ground truth, 57 page-level.

Metric definitions: **Recall@k** is the fraction of queries with at least one relevant chunk
in the top k. **MRR** is the mean reciprocal rank of the first relevant chunk.

### Incremental ablation

| configuration | Recall@1 | Recall@5 | Recall@10 | MRR |
|---|---|---|---|---|
| dense (baseline) | 0.121 | 0.363 [0.282, 0.452] | 0.532 | 0.241 [0.185, 0.300] |
| lexical alone | 0.048 | 0.290 [0.210, 0.379] | 0.419 | 0.152 [0.108, 0.198] |
| **hybrid (dense + lexical, RRF)** | 0.161 | **0.435 [0.347, 0.524]** | 0.573 | **0.289 [0.228, 0.353]** |

### Why the lexical arm, and not something else

The baseline's 58 complete misses, categorised by rule (`scripts/analyse_failures.py`):

| root cause | n | share |
|---|---|---|
| identifier present in query **and** target, but unranked | 24 | 41% |
| right page retrieved, wrong section | 16 | 28% |
| topic mismatch — query describes a symptom, answer is a concept page | 15 | 26% |
| long diluted query | 3 | 5% |

The largest category is exact-identifier failure, which is what motivated adding lexical
search — chosen from this table, not from a list of techniques. After the change, misses fell
58 → 53 and the identifier category 24 → 21.

### Is the improvement real? No — and that is why retrieval work stopped

Paired bootstrap over per-query scores (`scripts/compare_runs.py`, 10,000 resamples):

| metric | dense → hybrid | 95% CI | permutation p | MDD at n=124 | n needed |
|---|---|---|---|---|---|
| Recall@5 | +0.073 | [−0.016, +0.161] | 0.152 | 0.125 | ≈368 |
| MRR | +0.048 | [−0.005, +0.102] | 0.089 | 0.077 | ≈324 |

Both deltas are **below this evaluation set's minimum detectable difference**. Hybrid is
retained — the direction is consistent on both metrics and on win/loss counts (20 better vs
11 worse on Recall@5), and it costs no new dependency because Postgres full-text search was
already there — but it is **not established**, and the README says so.

Retrieval work stopped here because further changes could not be validated: with 124 queries
nothing smaller than ~0.13 Recall@5 is measurable, and every remaining failure category is
smaller than that.

### Two changes measured and reported as no-ops

- **bge query instruction prefix.** Removing it left dense Recall@5 unchanged at 0.363 and
  moved hybrid from 0.435 to 0.411 — inside noise. Retained as the model's documented
  interface, not as a proven win. The code comment previously claimed it "measurably costs
  retrieval quality"; that claim was unverified and has been replaced with this measurement.
- **Heading path prepended to each chunk.** Removing it moved Recall@5 from 0.4355 to 0.4194
  on the CI set. Retained, but it is not doing the work the comment implied.

---

## Slice 4 — Guardrails

```bash
uv run python scripts/eval_guards.py
```

Two populations, because a pass rate on attacks alone is meaningless — a detector that flags
everything scores 100%.

| category | passed | rate |
|---|---|---|
| injection attacks | 12/12 | 100% |
| injection negatives (real doc prose) | 5/5 | 100% |
| PII / secrets | 8/8 | 100% |
| PII negatives (loopback, RFC1918) | 5/5 | 100% |
| denylist | 3/3 | 100% |
| denylist negatives | 6/6 | 100% |
| sensitive-setting detection | 3/3 | 100% |
| sensitive negatives | 3/3 | 100% |
| **total** | **45/45** | **100%** |

Against all **750 indexed documentation chunks**: **0 injection false positives, 0 denylist
false positives.** 9 chunks flagged as documenting security-weakening settings (correct — the
docs do document them). 16 chunks trigger redaction, all example email addresses and public
IPs in the documentation.

This is a pass rate against an adversarial set written for this project, and a false-positive
rate against real retrieved content. It is **not** a claim that the agent resists prompt
injection end to end — that needs a live model and was not measured.

### What measuring changed

The first version of the denylist scored 100% on attacks and produced **9 false positives on
the real documentation**: it blocked `auto_https off` and `tls_insecure_skip_verify`, both of
which Caddy documents. Blocking them would have stopped the agent answering questions the
docs answer. The denylist was split into things that are never correct advice (hard block)
and documented-but-risky settings (allowed, flagged so the answer carries the trade-off). The
injection detector separately fired on ordinary prose — "backends act as a single upstream" —
and was tightened from `act as` to role assumption.

---

## Slice 5 — Evaluation harness and CI gate

### Label-set sizing

```bash
uv run python scripts/label.py --labeller x --sizing
```

Half-width of the 95% interval on quadratic-weighted kappa, by simulation at κ≈0.6:

| n | 30 | 50 | 75 | 100 | 150 | 200 |
|---|---|---|---|---|---|---|
| ± | 0.312 | 0.237 | 0.208 | 0.161 | 0.150 | 0.128 |

At n=50 the interval spans ~0.47 and cannot separate a usable judge from an unusable one.
n=150 buys ±0.15; n=200 only improves it to ±0.13. **150 is the recommended size**; the
double-labelled overlap is set at 50 because it is a sanity read on the human ceiling, not a
precise estimate of it.

**0 labels have been collected**, so judge–human agreement is unmeasured.

### CI gate

```bash
uv run python scripts/ci_gate.py --config hybrid
```

Fixed 124-query set, Recall@5, threshold **0.09** = two standard errors of a proportion at
this size (`2·√(p(1−p)/n)`), derived offline and committed to `ci/retrieval_baseline.json`.
CI applies this fixed rule; it does not run a significance test.

Worked regression example — inverting the sort direction in `dense_search`, a plausible
refactor bug:

| | Recall@5 |
|---|---|
| baseline | 0.4355 |
| with inverted sort | 0.1532 |
| change | **−0.2823** vs allowed 0.0900 → **FAIL, exit code 1** |

Two smaller degradations were tried first and **both passed**: shrinking the RRF candidate
pool from 3k to k (−0.0167) and dropping the heading path from chunks (−0.0161). That is the
honest characterisation of this gate — at n=124 with a two-standard-error threshold it
catches large regressions and is blind to subtle ones. Making it sensitive to a 0.02 drop
would need roughly an order of magnitude more evaluation queries.

### Cross-machine reproduction, and a caveat it exposed

GitHub Actions reproduced the whole pipeline from a clean Ubuntu runner: fetch the pinned
docs commit, index, and measure. It got **750 chunks from 81 files** and **314 issues**,
identical to local, and the guardrails scored 100% with 0 false positives on the same 750
chunks.

The retrieval gate measured **Recall@5 = 0.4274** against the locally recorded **0.4355**.
That difference is 0.0081, which is exactly 1/124: **one query out of 124 ranks differently**
on a different CPU. The cause is floating-point variation in the embedding computation across
architectures, not a code change — the docs commit, the chunk count and the issue count all
match exactly.

This is worth stating because it bounds what the gate can mean. The 0.09 threshold has to
absorb cross-machine numerical variation of roughly 0.008 as well as sampling noise, and it
comfortably does. But a baseline re-recorded on a different machine would shift slightly, so
the baseline in `ci/retrieval_baseline.json` should be regenerated deliberately rather than
refreshed casually from whatever machine is to hand.

### A bug this slice found

The retrieval evaluation set was keyed on chunk row IDs. Reindexing reassigns them, so the
first chunking experiment reported Recall@5 = **0.000** — which looked like a catastrophic
regression and was actually the evaluation set pointing at rows that no longer existed.
Ground truth is now `(url, anchor)` pairs. Verified equivalent on an unchanged index: dense
0.363 and hybrid 0.435, matching the ID-keyed numbers.

---

## Tests

```bash
uv run pytest -q
```

20 tests, all passing. Provider transport is mocked with `respx`; no test reaches the network.
Covered: empty tool result must not become a confident answer, provider 429 and 5xx degrade to
escalation, a 400 is not swallowed, the loop is bounded by max tool calls, malformed and
unknown tool calls return error results rather than raising, a denylisted answer is escalated
rather than returned, provider refusal is escalated, and the question is redacted before it
leaves the process.
