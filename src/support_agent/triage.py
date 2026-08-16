"""The triage cascade: cheap tier, LLM tier, human.

The cheap tier is a logistic regression over sentence-transformer embeddings. It answers only
when its confidence clears the gate that was tuned against a stated cost ratio; everything
else falls through. Urgency rules run first and override both tiers, because a security
report must reach a human whether or not a classifier is confident about its category.
"""

import json
import pickle
import re
import time
from dataclasses import dataclass
from functools import lru_cache

from support_agent import guards, prompts
from support_agent.embeddings import encode_documents
from support_agent.llm import LLMResult, structured
from support_agent.models import (
    Action,
    Category,
    Priority,
    TicketClassification,
    TicketFields,
    Tier,
)
from support_agent.settings import get_settings

# Matched against the ticket before any model runs. Each one names a class of ticket where a
# wrong automated decision is not recoverable by the user noticing and asking again.
URGENCY_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "security_report",
        re.compile(r"\b(?:CVE-\d{4}-\d+|vulnerabilit(?:y|ies)|exploit|RCE)\b", re.I),
    ),
    (
        "data_loss",
        re.compile(r"\b(?:data ?loss|lost all|corrupt(?:ed|ion)|deleted everything)\b", re.I),
    ),
    (
        "production_outage",
        re.compile(r"\b(?:production (?:is )?down|outage|all sites? down|500s? on every)\b", re.I),
    ),
]

VERSION = re.compile(r"\bv?(2\.\d+(?:\.\d+)?|1\.\d+(?:\.\d+)?)\b")
OS_HINTS = {
    "linux": re.compile(r"\b(?:ubuntu|debian|centos|alpine|linux|systemd)\b", re.I),
    "windows": re.compile(r"\bwindows\b", re.I),
    "macos": re.compile(r"\b(?:macos|mac os|darwin|homebrew)\b", re.I),
    "docker": re.compile(r"\b(?:docker|docker-compose|container)\b", re.I),
}
CADDYFILE_HINT = re.compile(r"```|reverse_proxy|handle_path|file_server|site block", re.I)
ERROR_LINE = re.compile(r"^.*\b(?:error|fatal|panic|refused|failed)\b.*$", re.I | re.MULTILINE)


@dataclass
class Decision:
    category: Category
    priority: Priority
    action: Action
    tier: Tier
    confidence: float
    fields: TicketFields
    escalation_reason: str | None
    latency_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    prompt_revision: str | None = None


@lru_cache(maxsize=1)
def _model():
    settings = get_settings()
    with settings.classifier_path.open("rb") as f:
        bundle = pickle.load(f)
    gate = json.loads(settings.gate_path.read_text(encoding="utf-8"))
    return bundle["clf"], gate


def extract_fields(text: str) -> TicketFields:
    """Regex extraction for the cheap path. Absent means null, never a guess."""
    version = VERSION.search(text)
    operating_system = next((name for name, p in OS_HINTS.items() if p.search(text)), None)
    error = ERROR_LINE.search(text)
    return TicketFields(
        caddy_version=version.group(1) if version else None,
        operating_system=operating_system,
        has_caddyfile=bool(CADDYFILE_HINT.search(text)),
        error_message=error.group(0).strip()[:500] if error else None,
    )


def urgency(text: str) -> str | None:
    return next((name for name, pattern in URGENCY_RULES if pattern.search(text)), None)


def priority_for(category: Category, urgent: str | None) -> Priority:
    """Rule-derived, not learned: the corpus carries no priority labels to train against."""
    if urgent:
        return Priority.URGENT
    if category is Category.BUG:
        return Priority.HIGH
    if category is Category.FEATURE:
        return Priority.LOW
    return Priority.NORMAL


def classify_cheap(text: str) -> tuple[Category, float]:
    clf, _ = _model()
    vector = encode_documents([text])
    probabilities = clf.predict_proba(vector)[0]
    index = int(probabilities.argmax())
    return Category(clf.classes_[index]), float(probabilities[index])


async def triage(subject: str, body: str) -> Decision:
    """Route one ticket. Redaction happens first: nothing unredacted reaches a provider."""
    started = time.monotonic()
    redaction = guards.redact(f"{subject}\n\n{body}")
    text = redaction.text

    if reason := urgency(text):
        return Decision(
            category=Category.BUG,
            priority=Priority.URGENT,
            action=Action.ESCALATE,
            tier=Tier.RULE,
            confidence=1.0,
            fields=extract_fields(text),
            escalation_reason=reason,
            latency_ms=(time.monotonic() - started) * 1000,
        )

    _, gate = _model()
    category, confidence = classify_cheap(text)

    threshold = (
        gate["auto_handle_threshold"] if category is Category.QUESTION else gate["route_threshold"]
    )
    if confidence >= threshold:
        return Decision(
            category=category,
            priority=priority_for(category, None),
            action=Action.AUTO_HANDLE if category is Category.QUESTION else Action.ROUTE,
            tier=Tier.CHEAP,
            confidence=confidence,
            fields=extract_fields(text),
            escalation_reason=None,
            latency_ms=(time.monotonic() - started) * 1000,
        )

    return await _llm_tier(text, started)


async def _llm_tier(text: str, started: float) -> Decision:
    """Only the tickets the cheap tier declined reach this, which is what makes it affordable."""
    result: LLMResult = await structured(
        system=prompts.load("triage"),
        user=text,
        schema=TicketClassification,
    )
    latency_ms = (time.monotonic() - started) * 1000

    if result.parsed is None:
        return Decision(
            category=Category.QUESTION,
            priority=Priority.NORMAL,
            action=Action.ESCALATE,
            tier=Tier.LLM,
            confidence=0.0,
            fields=TicketFields(),
            escalation_reason="llm_refused_or_empty",
            latency_ms=latency_ms,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            cost_usd=result.cost_usd,
            prompt_revision=prompts.revision("triage"),
        )

    parsed: TicketClassification = result.parsed
    settings = get_settings()
    _, gate = _model()
    threshold = gate["auto_handle_threshold"]

    if parsed.confidence < threshold:
        action, escalation_reason = Action.ESCALATE, "llm_below_threshold"
    elif parsed.category is Category.QUESTION:
        action, escalation_reason = Action.AUTO_HANDLE, None
    else:
        action, escalation_reason = Action.ROUTE, None

    if result.cost_usd > settings.max_cost_per_request_usd:
        action, escalation_reason = Action.ESCALATE, "cost_cap_exceeded"

    return Decision(
        category=parsed.category,
        priority=priority_for(parsed.category, None),
        action=action,
        tier=Tier.LLM,
        confidence=parsed.confidence,
        fields=parsed.fields,
        escalation_reason=escalation_reason,
        latency_ms=latency_ms,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        cost_usd=result.cost_usd,
        prompt_revision=prompts.revision("triage"),
    )
