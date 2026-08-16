# DECISIONS

Non-obvious choices, what was rejected, and why.

## Corpus: Caddy over SQLAlchemy, Pydantic and uv (2026-08-16)

Picked `caddyserver/caddy` (Apache-2.0). Measured on a 20-issue sample per candidate, 90% of
Caddy's question-labelled closed issues carry a maintainer reply of 400+ characters, against
70% for SQLAlchemy, 50% for Pydantic and 25% for uv. Rejected uv despite it having the most
question-labelled closed issues of anything checked (1,760): its answers are the thinnest,
consistent with a fast-moving project that closes questions by shipping a fix. Rejected DuckDB
and Polars because neither has a question-ish label, so the corpus filter would have had to be
a heuristic rather than the project's own triage. Caddy's questions are also mostly
configuration and usage questions, which is the job a support agent actually does.

## Drop pre-Caddy-2.0 issues (140 of 678)

The knowledge base is the current v2 documentation. Caddy 2.0 GA was 2020-05-04 and changed
the Caddyfile syntax wholesale, so v1-era answers describe configuration that no longer exists
and cannot be grounded in anything we retrieve over. Keeping them would manufacture
unanswerable questions and depress every downstream metric for a reason unrelated to the
system's quality.

## Keep issues closed as `not_planned` (140 of 314 kept)

The obvious move is to keep only `state_reason: completed`. Measured on the raw set before
applying it: 80% of `not_planned` issues have a 300+ character maintainer reply against 65% of
`completed` ones. For a question — as opposed to a bug — "not planned" usually means "answered, no code
change needed", which is exactly the case we want. Dropping them would have cost the better
half of the corpus.

## Strip the forum-redirect form letter before measuring answer length

Caddy maintainers append a standing message redirecting usage questions to the community
forum. It appeared in 27% of reference answers and inflated 66 of them past the length bar on
boilerplate alone. It is not part of the answer, so it is removed before the answer is measured
or stored. This took the corpus from a flattering 377 to an honest 314.

## Answer threshold: 300 characters of explanatory content

Set against the measured distribution of longest-maintainer-reply length rather than picked
round. Below roughly 300 characters, sampled replies were overwhelmingly acknowledgements
("Yep, that should do it.") rather than explanations. Quoted lines are excluded from the count
so that quoting the question does not buy an issue its way in; code blocks are kept, because a
Caddyfile snippet frequently *is* the answer.

## Reference answer = longest maintainer reply in the thread

A deliberate simplification with a known cost: in the 53% of kept threads with more than one
maintainer reply, the longest is not guaranteed to be the one that resolved the question, and
4% of chosen answers open by @-mentioning a third party, which suggests a mid-thread reply.
The full set of maintainer replies is retained per pair so this can be revisited without
re-fetching. Flagged for the hand-check rather than solved speculatively.

## Two scripts, not one

`fetch_issues.py` and `build_corpus.py` are separate because fetching is rate-limited and slow
while the filter rules get iterated on repeatedly. The split is there for a reason that already
exists, not for symmetry.

## Infrastructure deferred

No Postgres, FastAPI, Docker Compose or Alembic yet. Nothing in the corpus step needs them.
They arrive with the code that uses them in slice 1.
