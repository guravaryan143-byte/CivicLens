"""Turns ORM objects into API dictionaries. What a viewer may see is decided here, in one place."""
from __future__ import annotations

from typing import Any

from ..enums import OPEN_STATUSES, Provenance, Role, Visibility
from ..models import Report, ReportEvent, User, utcnow
from . import priority


def _is_officer(viewer: User | None) -> bool:
    return bool(viewer and viewer.role == Role.OFFICER)


def _is_owner(report: Report, viewer: User | None) -> bool:
    return bool(viewer and report.reporter_id == viewer.id)


def _my_role(report: Report, viewer: User | None) -> str | None:
    if viewer is None:
        return None
    if report.reporter_id == viewer.id:
        return "reporter"
    return "supporter" if any(s.user_id == viewer.id for s in report.supporters) else None


def _ai_badge(report: Report) -> dict[str, Any]:
    a = report.analysis
    if a is None:
        return {"provenance": Provenance.NONE.value, "model_name": "", "category_confidence": None}
    return {"provenance": a.provenance, "model_name": a.model_name,
            "category_confidence": (a.result or {}).get("category_confidence")}


def report_summary(report: Report, viewer: User | None = None) -> dict[str, Any]:
    now = utcnow()
    breached = bool(report.sla_due_at and report.status in {s.value for s in OPEN_STATUSES} and report.sla_due_at < now)
    data: dict[str, Any] = {
        "public_id": report.public_id, "category": report.category, "category_source": report.category_source,
        "severity": report.severity, "severity_source": report.severity_source, "status": report.status,
        "priority_level": report.priority_level, "supporters": 1 + len(report.supporters),
        "lat": report.lat, "lng": report.lng, "address_text": report.address_text,
        "location_tags": list(report.location_tags or []), "summary": report.summary,
        "has_image": bool(report.image_path), "is_demo": report.is_demo,
        "created_at": report.created_at, "updated_at": report.updated_at, "resolved_at": report.resolved_at,
        "sla_due_at": report.sla_due_at, "sla_breached": breached,
        "department": report.department.code if report.department else None,
        "ai": _ai_badge(report), "my_role": _my_role(report, viewer),
    }
    if _is_officer(viewer):
        data["priority_score"] = report.priority_score
        data["priority_override"] = report.priority_override
        data["assigned_to"] = ({"id": report.assignee.id, "name": report.assignee.full_name}
                               if report.assignee else None)
        data["reporter_name"] = report.reporter.full_name
    return data


def _event(ev: ReportEvent, report: Report, viewer: User | None) -> dict[str, Any]:
    officer = _is_officer(viewer)
    to_value = ev.to_value
    if ev.type == "assigned" and not officer:  # citizens see the department, not an individual's name
        to_value = report.department.name if (ev.to_value and report.department) else None
    data = {"id": ev.id, "type": ev.type, "from_value": ev.from_value if (officer or ev.type != "assigned") else None,
            "to_value": to_value, "note": ev.note, "visibility": ev.visibility, "actor_role": ev.actor_role,
            "created_at": ev.created_at}
    if officer and ev.actor:
        data["actor_name"] = ev.actor.full_name
    return data


def _analysis(report: Report) -> dict[str, Any] | None:
    a = report.analysis
    if a is None:
        return None
    r = a.result or {}
    return {
        "provenance": a.provenance, "model_name": a.model_name, "latency_ms": a.latency_ms,
        "created_at": a.created_at, "is_civic_issue": r.get("is_civic_issue", True),
        "rejection_reason": r.get("rejection_reason", ""), "evidence": r.get("evidence"),
        "ai_category": r.get("category"), "category_confidence": r.get("category_confidence"),
        "category_reasoning_en": r.get("category_reasoning_en", ""),
        "category_reasoning_local": r.get("category_reasoning_local", ""),
        "ai_severity": r.get("severity"),
        "severity_reasoning_en": r.get("severity_reasoning_en", ""),
        "severity_reasoning_local": r.get("severity_reasoning_local", ""),
        "hazards": r.get("hazards", []), "visual_description_en": r.get("visual_description_en", ""),
        "note_summary_en": r.get("note_summary_en", ""), "detected_language": r.get("detected_language", "none"),
        "category_overridden": r.get("category") is not None and r.get("category") != report.category,
        "severity_overridden": r.get("severity") is not None and r.get("severity") != report.severity,
    }


def report_detail(report: Report, viewer: User | None = None) -> dict[str, Any]:
    officer, owner = _is_officer(viewer), _is_owner(report, viewer)
    data = report_summary(report, viewer)
    data["analysis"] = _analysis(report)
    prio = priority.compute_priority(
        severity=report.severity, location_tags=list(report.location_tags or []),
        extra_supporters=len(report.supporters), created_at=report.created_at, status=report.status,
        resolved_at=report.resolved_at, override=report.priority_override)
    data["priority"] = prio.as_dict()
    events = [e for e in report.events if officer or e.visibility == Visibility.PUBLIC.value]
    data["timeline"] = [_event(e, report, viewer) for e in events]
    data["duplicate_of"] = None
    if report.duplicate_of_id and officer:
        data["duplicate_of"] = report.duplicate_of_id
    if officer or owner:
        data["note_original"] = report.note_original
        a = (report.analysis.result if report.analysis else None) or {}
        data["complaint_letter"] = ({"subject": a.get("complaint_subject_en", ""), "body": a.get("complaint_body_en", "")}
                                    if a.get("complaint_body_en") else None)
    data["can_support"] = bool(viewer and viewer.role == Role.CITIZEN and not owner and data["my_role"] is None
                               and report.status in {s.value for s in OPEN_STATUSES})
    return data


def draft_out(draft, duplicates: list[dict], duplicate_check: str) -> dict[str, Any]:
    a = draft.analysis
    return {
        "id": draft.id, "expires_at": draft.expires_at, "has_image": bool(draft.image_path),
        "analysis": a, "duplicates": duplicates, "duplicate_check": duplicate_check,
        "ai": {"provenance": draft.provenance, "model_name": draft.model_name, "latency_ms": draft.latency_ms},
        "note": draft.note, "lat": draft.lat, "lng": draft.lng, "address_text": draft.address_text,
        "location_tags": list(draft.location_tags or []),
    }
