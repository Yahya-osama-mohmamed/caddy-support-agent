"""HTTP surface: triage in, decisions and statistics out."""

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from support_agent import agent, triage
from support_agent.db import Ticket, get_session
from support_agent.llm import PRICING
from support_agent.models import Stats, TicketRequest, TicketResponse, TierStats
from support_agent.settings import get_settings

SessionDep = Annotated[AsyncSession, Depends(get_session)]

app = FastAPI(title="Caddy support agent", version="0.1.0")


def _to_response(row: Ticket) -> TicketResponse:
    return TicketResponse(
        id=row.id,
        client_request_id=row.client_request_id,
        category=row.category,
        priority=row.priority,
        action=row.action,
        tier=row.tier,
        confidence=row.confidence,
        fields=row.extracted,
        escalation_reason=row.escalation_reason,
        latency_ms=row.latency_ms,
        cost_usd=row.cost_usd,
        created_at=row.created_at,
    )


@app.post("/tickets", response_model=TicketResponse)
async def create_ticket(request: TicketRequest, session: SessionDep) -> TicketResponse:
    """Idempotent on client_request_id: a retry returns the original decision.

    The check is done twice: once optimistically, once by catching the unique violation,
    because two concurrent retries of the same request both pass the first check.
    """
    existing = await session.scalar(
        select(Ticket).where(Ticket.client_request_id == request.client_request_id)
    )
    if existing is not None:
        return _to_response(existing)

    decision = await triage.triage(request.subject, request.body)
    row = Ticket(
        client_request_id=request.client_request_id,
        subject=request.subject,
        body=request.body,
        category=decision.category,
        priority=decision.priority,
        action=decision.action,
        tier=decision.tier,
        confidence=decision.confidence,
        extracted=decision.fields.model_dump(),
        escalation_reason=decision.escalation_reason,
        latency_ms=decision.latency_ms,
        input_tokens=decision.input_tokens,
        output_tokens=decision.output_tokens,
        cost_usd=decision.cost_usd,
    )
    session.add(row)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        winner = await session.scalar(
            select(Ticket).where(Ticket.client_request_id == request.client_request_id)
        )
        if winner is None:
            raise
        return _to_response(winner)

    await session.refresh(row)
    return _to_response(row)


@app.get("/tickets/{ticket_id}", response_model=TicketResponse)
async def get_ticket(ticket_id: int, session: SessionDep) -> TicketResponse:
    row = await session.get(Ticket, ticket_id)
    if row is None:
        raise HTTPException(status_code=404, detail="ticket not found")
    return _to_response(row)


@app.get("/stats", response_model=Stats)
async def stats(session: SessionDep) -> Stats:
    rows = (await session.execute(select(Ticket))).scalars().all()
    if not rows:
        raise HTTPException(status_code=404, detail="no tickets recorded yet")

    def distribution(values: list[str]) -> TierStats:
        counts: dict[str, int] = {}
        for value in values:
            counts[value] = counts.get(value, 0) + 1
        total = len(values)
        return TierStats(
            counts=counts,
            fractions={k: round(v / total, 4) for k, v in counts.items()},
        )

    latencies = sorted(r.latency_ms for r in rows)
    total_cost = sum(r.cost_usd for r in rows)

    # The counterfactual: what every ticket would have cost had it gone straight to the LLM
    # tier, priced from the tickets that actually did.
    llm_rows = [r for r in rows if r.tier == "llm"]
    mean_llm_cost = sum(r.cost_usd for r in llm_rows) / len(llm_rows) if llm_rows else 0.0
    counterfactual = mean_llm_cost * len(rows)

    def percentile(sorted_values: list[float], q: float) -> float:
        if not sorted_values:
            return 0.0
        index = min(int(q * len(sorted_values)), len(sorted_values) - 1)
        return round(sorted_values[index], 2)

    return Stats(
        tickets=len(rows),
        tier_distribution=distribution([r.tier for r in rows]),
        action_distribution=distribution([r.action for r in rows]),
        cost_per_ticket_usd=round(total_cost / len(rows), 6),
        cost_if_llm_on_everything_usd=round(counterfactual, 6),
        cost_saving_fraction=(
            round(1 - total_cost / counterfactual, 4) if counterfactual > 0 else 0.0
        ),
        latency_p50_ms=percentile(latencies, 0.50),
        latency_p95_ms=percentile(latencies, 0.95),
    )


@app.get("/answer")
async def answer_stream(question: str, session: SessionDep) -> StreamingResponse:
    """Server-sent events. The agent loop is not token-streaming; what streams is stage
    progress, which is what a support operator watching a ticket actually wants to see."""

    async def events() -> AsyncIterator[str]:
        yield "event: stage\ndata: retrieving\n\n"
        result = await agent.answer(session, question)
        yield "event: stage\ndata: answering\n\n"
        payload = {
            "answer": result.answer,
            "escalated": result.escalated,
            "escalation_reason": result.escalation_reason,
            "citations": result.citations,
            "tool_calls": result.tool_calls,
            "cost_usd": round(result.cost_usd, 6),
            "latency_ms": round(result.latency_ms, 1),
            "prompt_revision": result.prompt_revision,
        }
        yield f"event: result\ndata: {json.dumps(payload)}\n\n"
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.get("/health")
async def health(session: SessionDep) -> dict:
    settings = get_settings()
    since = datetime.now(UTC) - timedelta(days=1)
    spent = await session.scalar(
        select(func.coalesce(func.sum(Ticket.cost_usd), 0.0)).where(Ticket.created_at >= since)
    )
    return {
        "status": "ok",
        "model": settings.llm_model,
        "model_priced": settings.llm_model in PRICING,
        "llm_configured": bool(settings.anthropic_api_key),
        "daily_spend_usd": round(float(spent or 0.0), 6),
        "daily_cap_usd": settings.max_daily_cost_usd,
        "daily_cap_breached": float(spent or 0.0) >= settings.max_daily_cost_usd,
    }
