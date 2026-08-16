# RESULTS

Every number here came from code that ran in this repository. Where something was sampled
rather than measured in full, the sample size is stated.

---

## Corpus selection — 2026-08-16

Candidate survey. Source: GitHub REST API (`search/issues` for counts, `git/trees` for docs
size), queried 2026-08-16. Docs size is raw bytes of `.md`/`.mdx`/`.rst` files including
markup, not rendered words.

| repo | licence | closed issues | closed + question label | prose docs |
|---|---|---|---|---|
| caddyserver/caddy | Apache-2.0 | 4,398 | 678 | 683 KB / 81 files (`caddyserver/website`) |
| sqlalchemy/sqlalchemy | MIT | 8,081 | 663 | 2.14 MB / 152 files excl. changelog |
| pydantic/pydantic | MIT | 5,165 | 634 | 703 KB / 89 files |
| astral-sh/uv | Apache-2.0 | 6,863 | 1,760 | 540 KB / 81 files |

Answer-substance probe. **Sample of the 20 most recent question-labelled closed issues per
repo**, so it reflects current maintainer behaviour, not full history. "Substantive" = the
longest non-OP reply is at least 400 characters.

| repo | median non-OP replies | median longest reply | % substantive | % short pointer only |
|---|---|---|---|---|
| caddyserver/caddy | 1.0 | 590 chars | 90% | 0% |
| sqlalchemy/sqlalchemy | 1.5 | 718 chars | 70% | 0% |
| pydantic/pydantic | 2.0 | 406 chars | 50% | 5% |
| astral-sh/uv | 2.0 | 262 chars | 25% | 10% |

Caddy was selected. See DECISIONS.md.

---

## Corpus filtering — 2026-08-16

```bash
GITHUB_TOKEN=$(gh auth token) uv run python scripts/fetch_issues.py
```
```bash
uv run python scripts/build_corpus.py
```

Fetched 678 closed issues labelled `question :grey_question:` from `caddyserver/caddy`,
matching the API's own count of 678 exactly. 0 pull requests were returned by the label filter.

| stage | count |
|---|---|
| raw closed question-labelled issues | 678 |
| dropped — answer under 300 chars of explanatory content | 194 |
| dropped — created before Caddy 2.0 GA (2020-05-04) | 140 |
| dropped — question body under 80 chars | 24 |
| dropped — no maintainer reply at all | 5 |
| dropped — answer is a bare pointer ("fixed in #123") | 1 |
| **kept** | **314** (46% of raw) |

Of the 314 kept, **130** have a maintainer reply citing a `caddyserver.com/docs` URL. These
are the seed for the slice-2 retrieval evaluation set, since they are real maintainer-authored
question-to-documentation linkage rather than generated labels.

Composition of the kept set:

- Year spread 2020–2026, evenly distributed: no single year holds more than 20%.
- Reference answer length: median 586 chars, mean 813, max 5,029 — after quote and
  boilerplate stripping.
- Question length: median 787 chars.
- Answer authors: mholt (119), francislavoie (110), mohammed90 (78), then a short tail.
- Closed as `completed` 174, `not_planned` 140.

### Known limitations, not yet resolved

- **Reference answer selection is a heuristic.** The longest maintainer reply is taken as the
  reference. 53% of kept threads have more than one maintainer reply, and 4% of chosen answers
  open by @-mentioning a third party, which suggests a mid-thread reply rather than the
  resolving one.
- **Residual bug-report contamination is unmeasured.** The filters are structural; they cannot
  tell a mislabelled bug report from a genuine question. Quantifying this is the purpose of the
  hand-check sample.
- The 20-issue probes above are small and recency-biased. They informed corpus *selection*
  only; nothing downstream depends on them.

Hand-check sample: `data/corpus/handcheck_sample.md`, 30 pairs drawn with seed 20260816.

---

## Environment

Python 3.12.11 (via uv 0.8.22), Windows 11. No model inference has been run yet, so there are
no latency, token or cost figures to report.
