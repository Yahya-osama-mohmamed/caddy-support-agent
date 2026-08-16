"""Request and response schemas.

`TicketFields` doubles as the structured-output schema for the LLM tier: every field is
optional and defaults to null, because a guessed Caddy version is worse than a missing one —
downstream code can ask for the version, but it must not be told a plausible fiction.
"""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class Category(StrEnum):
    BUG = "bug"
    FEATURE = "feature"
    QUESTION = "question"
    DOCUMENTATION = "documentation"


class Priority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class Action(StrEnum):
    AUTO_HANDLE = "auto_handle"
    ROUTE = "route"
    ESCALATE = "escalate"


class Tier(StrEnum):
    CHEAP = "cheap"
    LLM = "llm"
    RULE = "rule"


class TicketFields(BaseModel):
    model_config = {"extra": "forbid"}

    caddy_version: str | None = Field(default=None, description="Version if stated, else null")
    operating_system: str | None = Field(default=None, description="OS if stated, else null")
    has_caddyfile: bool = Field(default=False, description="Whether a Caddyfile is included")
    error_message: str | None = Field(default=None, description="Verbatim error, else null")


class TicketClassification(BaseModel):
    """What the LLM tier returns. Mirrors the cheap tier's output so the cascade is uniform."""

    model_config = {"extra": "forbid"}

    category: Category
    confidence: float = Field(ge=0.0, le=1.0)
    fields: TicketFields
    reasoning: str = Field(description="One sentence explaining the category choice")


class TicketRequest(BaseModel):
    client_request_id: str = Field(
        min_length=1, max_length=128, description="Idempotency key supplied by the caller"
    )
    subject: str = Field(min_length=1, max_length=500)
    body: str = Field(min_length=1, max_length=50_000)


class TicketResponse(BaseModel):
    id: int
    client_request_id: str
    category: Category
    priority: Priority
    action: Action
    tier: Tier
    confidence: float
    fields: TicketFields
    escalation_reason: str | None
    latency_ms: float
    cost_usd: float
    created_at: datetime


class TierStats(BaseModel):
    counts: dict[str, int]
    fractions: dict[str, float]


class Stats(BaseModel):
    tickets: int
    tier_distribution: TierStats
    action_distribution: TierStats
    cost_per_ticket_usd: float
    cost_if_llm_on_everything_usd: float
    cost_saving_fraction: float
    latency_p50_ms: float
    latency_p95_ms: float
