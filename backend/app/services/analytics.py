"""Officer analytics. Aggregation is done in Python (prototype scale); hotspots are rule-based grid clusters."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..enums import OPEN_STATUSES, Status
from ..models import Report, utcnow

CELL_DEG = 0.005  # ≈ 500 m grid cells
OPEN_VALUES = {s.value for s in OPEN_STATUSES}


def hotspots(reports: list[Report], limit: int = 8) -> list[dict]:
    cells: dict[tuple[int, int], list[Report]] = defaultdict(list)
    for r in reports:
        if r.status in OPEN_VALUES:
            cells[(math.floor(r.lat / CELL_DEG), math.floor(r.lng / CELL_DEG))].append(r)
    spots = []
    for (gy, gx), rows in cells.items():
        if len(rows) < 2:
            continue
        lat = sum(r.lat for r in rows) / len(rows)
        lng = sum(r.lng for r in rows) / len(rows)
        cats = Counter(r.category for r in rows)
        labels = Counter(r.address_text for r in rows if r.address_text)
        avg_prio = sum(r.priority_score for r in rows) / len(rows)
        spots.append({
            "id": f"{gy}:{gx}", "center_lat": round(lat, 5), "center_lng": round(lng, 5), "count": len(rows),
            "avg_priority": round(avg_prio, 1), "max_severity": max(r.severity for r in rows),
            "dominant_category": cats.most_common(1)[0][0], "categories": dict(cats),
            "label": labels.most_common(1)[0][0] if labels else f"Area near {lat:.3f}, {lng:.3f}",
            "report_ids": [r.public_id for r in sorted(rows, key=lambda x: -x.priority_score)[:5]],
            "score": len(rows) * avg_prio})
    spots.sort(key=lambda s: -s["score"])
    seen: Counter = Counter()
    for s in spots:  # two grid cells can share one landmark label: keep them distinguishable
        s.pop("score")
        seen[s["label"]] += 1
        if seen[s["label"]] > 1:
            s["label"] = f'{s["label"]} ({seen[s["label"]]})'
    return spots[:limit]


def overview(db: Session, days: int = 30) -> dict:
    now = utcnow()
    since = now - timedelta(days=days)
    reports = [r for r in db.scalars(select(Report)).unique().all() if r.status != Status.DUPLICATE.value]
    open_r = [r for r in reports if r.status in OPEN_VALUES]
    created = [r for r in reports if r.created_at >= since]
    resolved_period = [r for r in reports if r.resolved_at and r.resolved_at >= since]

    hours = [(r.resolved_at - r.created_at).total_seconds() / 3600 for r in resolved_period]
    met = [r for r in resolved_period if r.sla_due_at and r.resolved_at <= r.sla_due_at]

    trend = []
    for i in range(days - 1, -1, -1):
        day = (now - timedelta(days=i)).date()
        trend.append({"date": day.isoformat(),
                      "created": sum(1 for r in reports if r.created_at.date() == day),
                      "resolved": sum(1 for r in reports if r.resolved_at and r.resolved_at.date() == day)})

    by_cat = Counter(r.category for r in created)
    return {
        "period_days": days,
        "totals": {
            "total": len(reports), "open": len(open_r),
            "resolved": sum(1 for r in reports if r.status == Status.RESOLVED.value),
            "rejected": sum(1 for r in reports if r.status == Status.REJECTED.value),
            "created_in_period": len(created), "resolved_in_period": len(resolved_period),
            "unassigned_open": sum(1 for r in open_r if r.assigned_to_id is None)},
        "by_status": [{"status": k, "count": v} for k, v in Counter(r.status for r in reports).most_common()],
        "by_category": [{"category": k, "count": v} for k, v in by_cat.most_common()],
        "by_severity_open": [{"severity": s, "count": sum(1 for r in open_r if r.severity == s)} for s in range(1, 6)],
        "sla": {"breached_open": sum(1 for r in open_r if r.sla_due_at and r.sla_due_at < now),
                "avg_resolution_hours": round(sum(hours) / len(hours), 1) if hours else None,
                "met_pct": round(100 * len(met) / len(resolved_period)) if resolved_period else None},
        "critical_open": sum(1 for r in open_r if r.priority_level == "critical"),
        "trend": trend,
        "hotspots": hotspots(reports),
        "demo_records": sum(1 for r in reports if r.is_demo),
        "generated_at": now,
    }


def public_stats(db: Session) -> dict:
    reports = [r for r in db.scalars(select(Report)).unique().all()
               if r.status not in (Status.DUPLICATE.value, Status.REJECTED.value)]
    now = utcnow()
    month = now - timedelta(days=30)
    return {
        "open": sum(1 for r in reports if r.status in OPEN_VALUES),
        "resolved": sum(1 for r in reports if r.status == Status.RESOLVED.value),
        "resolved_last_30_days": sum(1 for r in reports if r.resolved_at and r.resolved_at >= month),
        "total": len(reports),
        "by_category": [{"category": k, "count": v} for k, v in Counter(r.category for r in reports).most_common()],
        "demo_records": sum(1 for r in reports if r.is_demo),
        "all_demo": bool(reports) and all(r.is_demo for r in reports),
    }
