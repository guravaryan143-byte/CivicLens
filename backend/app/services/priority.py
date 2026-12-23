"""Rule-based priority. Deterministic and explainable — deliberately NOT an AI output.

score (0-100) = severity (40) + location sensitivity (20) + community support (20) + age (20)
A safety floor guarantees severe issues never show as low priority.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ..enums import OPEN_STATUSES, PriorityLevel, Status

MAX_POINTS = {"severity": 40.0, "location": 20.0, "community": 20.0, "age": 20.0}
LOCATION_POINTS = {"hospital": 20.0, "school": 18.0, "main_road": 14.0, "crowded_area": 14.0, "residential": 6.0}
AGE_FULL_POINTS_DAYS = 14.0
COMMUNITY_SATURATION = 10  # additional supporters at which the component is maxed out
_ORDER = [PriorityLevel.LOW, PriorityLevel.MEDIUM, PriorityLevel.HIGH, PriorityLevel.CRITICAL]


@dataclass
class PriorityResult:
    score: float
    level: str
    components: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    override: str | None = None
    rule_based: bool = True

    def as_dict(self) -> dict:
        return {"score": round(self.score, 1), "level": self.level, "components": self.components,
                "notes": self.notes, "override": self.override, "rule_based": True}


def _level_for(score: float) -> PriorityLevel:
    if score >= 65:
        return PriorityLevel.CRITICAL
    if score >= 45:
        return PriorityLevel.HIGH
    if score >= 25:
        return PriorityLevel.MEDIUM
    return PriorityLevel.LOW


def _raise_to(level: PriorityLevel, minimum: PriorityLevel) -> PriorityLevel:
    return _ORDER[max(_ORDER.index(level), _ORDER.index(minimum))]


def compute_priority(*, severity: int, location_tags: list[str], extra_supporters: int,
                     created_at: datetime, status: str, resolved_at: datetime | None = None,
                     override: str | None = None, now: datetime | None = None) -> PriorityResult:
    now = now or datetime.now(timezone.utc)
    end = resolved_at if (resolved_at and status not in {s.value for s in OPEN_STATUSES}) else now
    age_days = max(0.0, (end - created_at).total_seconds() / 86400)

    sev_pts = (min(5, max(1, severity)) - 1) / 4 * MAX_POINTS["severity"]
    tag_pts = {t: LOCATION_POINTS.get(t, 0.0) for t in location_tags}
    loc_tag, loc_pts = (max(tag_pts.items(), key=lambda kv: kv[1]) if tag_pts else (None, 0.0))
    com_pts = min(MAX_POINTS["community"],
                  MAX_POINTS["community"] * math.log2(1 + max(0, extra_supporters)) / math.log2(1 + COMMUNITY_SATURATION))
    age_pts = min(MAX_POINTS["age"], age_days / AGE_FULL_POINTS_DAYS * MAX_POINTS["age"])

    components = [
        {"key": "severity", "points": round(sev_pts, 1), "max": MAX_POINTS["severity"],
         "detail": f"AI/officer severity {severity} of 5"},
        {"key": "location", "points": round(loc_pts, 1), "max": MAX_POINTS["location"],
         "detail": f"near {loc_tag.replace('_', ' ')}" if loc_tag else "no sensitive location tagged"},
        {"key": "community", "points": round(com_pts, 1), "max": MAX_POINTS["community"],
         "detail": f"{extra_supporters} other resident(s) affected"},
        {"key": "age", "points": round(age_pts, 1), "max": MAX_POINTS["age"],
         "detail": f"open for {age_days:.1f} day(s)"},
    ]
    score = sev_pts + loc_pts + com_pts + age_pts
    level = _level_for(score)
    notes: list[str] = []

    floor = PriorityLevel.HIGH if severity >= 5 else PriorityLevel.MEDIUM if severity == 4 else None
    if floor and _ORDER.index(level) < _ORDER.index(floor):
        level = _raise_to(level, floor)
        notes.append(f"Safety floor: severity {severity} is never ranked below {floor.value}.")
    if override:
        notes.append(f"Officer override applied: {override}.")
        level = PriorityLevel(override)
    return PriorityResult(score=score, level=level.value, components=components, notes=notes,
                          override=override)


def refresh(report, *, now: datetime | None = None) -> PriorityResult:
    """Recompute and cache priority on a Report instance (caller commits)."""
    res = compute_priority(
        severity=report.severity, location_tags=list(report.location_tags or []),
        extra_supporters=len(report.supporters), created_at=report.created_at, status=report.status,
        resolved_at=report.resolved_at, override=report.priority_override, now=now)
    report.priority_score = round(res.score, 2)
    report.priority_level = res.level
    return res


def is_open(status: str) -> bool:
    return status in {s.value for s in OPEN_STATUSES}
