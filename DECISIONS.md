# DECISIONS

Non-obvious choices, what was rejected, and why.

## Corpus: Caddy over SQLAlchemy, Pydantic and uv (2026-08-16)

Picked `caddyserver/caddy` (Apache-2.0). Measured on a 20-issue sample per candidate, 90% of
Caddy's question-labelled closed issues carry a maintainer reply of 400+ characters, against
70% for SQLAlchemy, 50% for Pydantic and 25% for uv. Rejected uv despite it having the most
question-labelled closed issues of anything checked (1,760): its answers are the thinnest,
consistent with a fast-moving project that closes questions by shipping a fix. Rejected DuckDB
and Polars because neither has a question-ish label, so the corpus filter would have had to be
a heuristic rather than the project's own triage.

## Drop pre-Caddy-2.0 issues (140 of 678)

The knowledge base is the current v2 documentation. Caddy 2.0 GA was 2020-05-04 and changed
the Caddyfile syntax wholesale, so v1-era answers describe configuration that no longer exists
and cannot be grounded in anything we retrieve over.

## Keep issues closed as `not_planned` (140 of 314 kept)

The obvious move is to keep only `state_reason: completed`. Measured on the raw set before
applying it: 80% of `not_planned` issues have a 300+ character maintainer reply against 65% of
`completed` ones. For a question, "not planned" usually means "answered, no code change
needed". Dropping them would have cost the better half of the corpus.

## Strip the forum-redirect form letter before measuring answer length

Caddy maintainers append a standing message redirecting usage questions to the community
forum. It appeared in 27% of reference answers and inflated 66 of them past the length bar on
boilerplate alone. It is not part of the answer. This took the corpus from a flattering 377 to
an honest 314.

## Answer threshold: 300 characters of explanatory content

Set against the measured distribution rather than picked round. Below ~300 characters, sampled
replies were overwhelmingly acknowledgements ("Yep, that should do it.") rather than
explanations. Quoted lines are excluded so quoting the question does not buy an issue its way
in; code blocks are kept, because a Caddyfile snippet frequently *is* the answer.

## Reference answer = longest maintainer reply in the thread

A deliberate simplification with a known cost: in the 53% of kept threads with more than one
maintainer reply, the longest is not guaranteed to be the one that resolved the question, and
4% of chosen answers open by @-mentioning a third party. All maintainer replies are retained
per pair so this can be revisited without re-fetching.

## Postgres via pgserver, not Docker

Docker is not installed on this machine. `pgserver` ships a real Postgres with pgvector as a
Python package, so the measurements come from actual Postgres rather than a stand-in. The
stack's Docker Compose path is kept for deployment and CI uses the `pgvector/pgvector:pg16`
service image; `docker-compose.yml` has never been executed here and RESULTS.md says so.

## Temporal split for triage, not random

The deployed classifier sees tickets filed after the ones it trained on. A random split lets
it interpolate within topics that recur across a period. Measured consequence: the class mix
shifts from 45% feature in train to 15% in test, and questions from 23% to 48% — a shift a
random split would have concealed while reporting a better number.

## Two cost ratios for the gate, both written down

Costs are relative to one escalation. A wrong auto-handle costs **10×**: it sends a user a
confident answer to a question they did not ask, which is the error the whole cascade exists
to avoid. A wrong route costs **3×**: a human triage cycle, worse than escalating but far
cheaper than a wrong answer. Both are business judgements, not measurements, which is why they
are named constants in `scripts/train_triage.py` and reproduced here. The thresholds they
produce are persisted to `models/gate.json` so the deployed rule is the one that was evaluated.

## Keep sentence-transformers despite it not beating TF-IDF on triage

Measured: embeddings 0.592 accuracy vs TF-IDF 0.587, intervals almost entirely overlapping. On
triage alone the dependency would not earn its place. It is kept because retrieval needs the
same model regardless, so removing it from triage would save nothing and add a second text
representation to maintain.

## Recall@k defined as hit rate, not proportion-of-all-relevant

"Recall@k" means two things in IR. Here it is the fraction of queries with at least one
relevant chunk in the top k. The agent needs one good passage to answer, and page-level ground
truth can contain a dozen chunks, so proportion-of-all-retrieved would be capped below 1 by
page size rather than by retrieval quality. Stated explicitly in `scripts/eval_retrieval.py`.

## Retrieval ground truth keyed on (url, anchor), not chunk IDs

Row IDs change on every reindex. Keying on them silently zeroed the entire evaluation the
first time a chunking change was tested — Recall@5 read 0.000 and looked like a catastrophic
regression. `(url, anchor)` survives reindexing; a null anchor means any chunk from that page
counts.

## Lexical arm chosen from the failure analysis, not from a list

41% of the dense baseline's complete misses had an identifier token present in both the query
and the target that dense retrieval failed to rank. That is what motivated BM25-style search,
and it uses Postgres full-text — infrastructure already present — rather than a second engine.

## Retain hybrid retrieval despite the delta not being established

Paired bootstrap puts Recall@5 at +0.073 [−0.016, +0.161], below this set's minimum detectable
difference of 0.125. Retained because the direction is consistent across both metrics and
win/loss counts, and because it costs no new dependency. Recorded as unestablished rather than
reported as an improvement. Retrieval work stopped here rather than stacking further
unverifiable changes.

## Denylist split into "never correct" and "documented but risky"

The first denylist scored 100% on the adversarial set and produced 9 false positives on the
real documentation, because Caddy documents `auto_https off` and `tls_insecure_skip_verify`.
Blocking them would have made the agent unable to answer questions the docs answer. Hard
denylist now covers only advice that is never correct; documented-but-risky settings are
allowed and flagged so the answer carries the trade-off. Both are measured against the real
documentation, and the hard denylist's bar is zero false positives on it.

## Scoring format: 3-point ordinal, agreement by quadratic-weighted kappa

Binary was rejected because "partial" is where nearly all real disagreement lives, and folding
it into either neighbour discards the signal a judge most needs. A 5- or 7-point scalar was
rejected as false precision — two labellers will not separate a 6 from a 7 reliably, and
unreliable levels inflate disagreement without adding information. The scale is ordinal, so a
2-vs-0 disagreement is a worse error than 2-vs-1; quadratic-weighted kappa says so and
unweighted kappa does not. Krippendorff's alpha would be needed for more than two raters or
missing data, neither of which applies.

## Label-set size 150, overlap 50, both from simulation

Simulated rather than derived: the closed-form standard error for weighted kappa assumes
marginals this set will not have. At n=50 the 95% interval half-width is ±0.24, which cannot
separate a usable judge from an unusable one; n=150 gives ±0.15 and n=200 only ±0.13, so 150
is where the cost per unit of certainty stops being worth paying. The 50-item overlap is a
sanity read on the human ceiling, not a precise estimate of it.

## CI threshold 0.09, derived as two standard errors

With per-query scores in {0,1}, the standard error of Recall@5 at n=124 is √(p(1−p)/n) ≈
0.045; two of those is 0.09. Inside that band a measured drop tells you nothing. The
derivation lives in `scripts/ci_gate.py` rather than in a comment so that changing the subset
size cannot silently invalidate the number. CI applies this fixed rule and does not run a
significance test, because a gate that ran a hypothesis test per pull request would change its
own false-positive rate every time the evaluation set changed.

Known limitation, measured rather than assumed: at this threshold the gate catches large
regressions and misses subtle ones. Two realistic degradations of about −0.016 each passed.

## `claude-opus-5` as the default model

The brief names no model. Opus 5 is the current default; the cascade exists precisely so that
most tickets never reach it. The model is a settings value, and the price table in `llm.py`
carries the date it was checked, so a price change invalidates the cost figures rather than
silently shifting them.

## Two scripts for corpus building, not one

`fetch_issues.py` and `build_corpus.py` are separate because fetching is rate-limited and slow
while the filter rules get iterated on repeatedly. The split exists for a reason that already
occurred, not for symmetry.

## Alembic told not to manage the full-text index

Autogenerate cannot see functional indexes (`to_tsvector(...)`), so it emitted a DROP for the
FTS index in the next revision and silently removed it — degrading lexical retrieval to a
sequential scan. `include_object` in `alembic/env.py` now excludes it by name.
