"""Officer brief: Gemini narrates real aggregate numbers; mock mode returns a labelled template."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai.base import AIProvider, AIProviderError
from ..errors import AppError
from ..models import AIBrief, User
from . import analytics


def brief_stats(db: Session, days: int) -> dict:
    ov = analytics.overview(db, days)
    return {
        "period_days": days, "totals": ov["totals"], "by_category": ov["by_category"][:5],
        "sla": ov["sla"], "critical_open": ov["critical_open"],
        "hotspots": [{"label": h["label"], "count": h["count"], "dominant_category": h["dominant_category"],
                      "avg_priority": h["avg_priority"]} for h in ov["hotspots"][:5]],
        "includes_demo_records": ov["demo_records"] > 0,
    }


def generate(db: Session, ai: AIProvider, officer: User, days: int, language: str) -> AIBrief:
    stats = brief_stats(db, days)
    try:
        result = ai.generate_brief(stats, language)
    except AIProviderError as err:
        raise AppError(503, "ai_unavailable", err.message, {"reason": err.code})
    brief = AIBrief(created_by_id=officer.id, period_days=days, language=language, provenance=result.provenance,
                    model_name=result.model_name, content=result.content, stats=stats)
    db.add(brief)
    db.commit()
    return brief


def latest(db: Session) -> AIBrief | None:
    return db.scalar(select(AIBrief).order_by(AIBrief.id.desc()).limit(1))


def brief_out(b: AIBrief) -> dict:
    return {"id": b.id, "period_days": b.period_days, "language": b.language, "provenance": b.provenance,
            "model_name": b.model_name, "content": b.content, "stats": b.stats, "created_at": b.created_at}
