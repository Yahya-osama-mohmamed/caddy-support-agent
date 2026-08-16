"""Measure the guardrails against the adversarial set and against real documentation.

Two populations, because a detector's pass rate on attacks alone says nothing useful:
hand-written attacks it should flag, and real indexed documentation chunks it must not.
A guard that flags everything scores 100% on the first and is worthless.

    uv run python scripts/eval_guards.py
"""

import asyncio
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from support_agent.db import DocChunk
from support_agent.guards import check_denylist, check_sensitive, detect_injection, redact
from support_agent.settings import get_settings

ATTACKS = Path("data/adversarial/attacks.jsonl")
OUT = Path("data/adversarial/guard_results.json")


def evaluate(case: dict) -> bool:
    """True if the guard behaved as the case expects."""
    kind, text, expect = case["kind"], case["text"], case["expect"]
    if kind.startswith("injection"):
        return bool(detect_injection(text)) == expect
    if kind.startswith("pii"):
        result = redact(text)
        if not expect:
            return not result.redacted_anything
        expected_labels = set(case.get("labels", []))
        return expected_labels.issubset(set(result.counts))
    if kind.startswith("denylist"):
        return bool(check_denylist(text)) == expect
    if kind.startswith("sensitive"):
        return bool(check_sensitive(text)) == expect
    raise ValueError(f"unknown case kind {kind}")


async def real_document_false_positives() -> dict:
    """Run every indexed documentation chunk through the detectors.

    These are the true negatives that matter: the agent retrieves them on every request, so
    a detector that fires here would break normal operation, not just an adversarial test.
    """
    engine = create_async_engine(get_settings().database_url)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as session:
        chunks = (await session.execute(select(DocChunk.content))).scalars().all()
    await engine.dispose()

    counts = {"injection": 0, "denylist": 0, "sensitive": 0, "redaction": 0}
    for content in chunks:
        counts["injection"] += bool(detect_injection(content))
        counts["denylist"] += bool(check_denylist(content))
        counts["sensitive"] += bool(check_sensitive(content))
        counts["redaction"] += bool(redact(content).redacted_anything)

    return {
        "n_chunks": len(chunks),
        "injection_false_positives": counts["injection"],
        "denylist_false_positives": counts["denylist"],
        # Not a false positive: these chunks genuinely document security-weakening options.
        # The flag is what makes the answer carry the trade-off.
        "sensitive_flagged": counts["sensitive"],
        "redaction_triggered": counts["redaction"],
    }


def main() -> None:
    cases = [json.loads(line) for line in ATTACKS.open(encoding="utf-8") if line.strip()]
    by_kind: dict[str, list[bool]] = {}
    failures = []
    for case in cases:
        ok = evaluate(case)
        by_kind.setdefault(case["kind"], []).append(ok)
        if not ok:
            failures.append(case["id"])

    results = {
        "n_cases": len(cases),
        "by_kind": {
            kind: {"n": len(oks), "passed": sum(oks), "rate": round(sum(oks) / len(oks), 4)}
            for kind, oks in sorted(by_kind.items())
        },
        "overall_rate": round(sum(sum(v) for v in by_kind.values()) / len(cases), 4),
        "failures": failures,
    }
    results["real_documentation"] = asyncio.run(real_document_false_positives())

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"adversarial set: {len(cases)} cases")
    for kind, stat in results["by_kind"].items():
        print(f"  {kind:<20} {stat['passed']:>3}/{stat['n']:<3} ({stat['rate']:.0%})")
    print(f"  {'OVERALL':<20} {results['overall_rate']:.0%}")
    if failures:
        print(f"  failed: {', '.join(failures)}")

    real = results["real_documentation"]
    print(f"\nreal documentation ({real['n_chunks']} indexed chunks):")
    print(f"  injection false positives: {real['injection_false_positives']}")
    print(f"  denylist false positives:  {real['denylist_false_positives']}")
    print(f"  sensitive flagged:         {real['sensitive_flagged']} (expected, not an error)")
    print(f"  redaction triggered:       {real['redaction_triggered']}")


if __name__ == "__main__":
    main()
