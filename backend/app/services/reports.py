"""Report lifecycle: create from draft, support, officer actions, listing queries."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..ai.schemas import VisionAnalysis
from ..config import Settings
from ..enums import (CATEGORY_DEPARTMENT, OPEN_STATUSES, SLA_HOURS, STATUS_TRANSITIONS, Category, Provenance,
                     Role, Source, Status, Visibility)
from ..errors import AppError, conflict, not_found
from ..models import (AnalysisDraft, Department, Report, ReportAnalysis, ReportEvent, ReportSupporter, User,
                      utcnow)
from ..schemas import ConfirmIn
from . import priority, uploads

OPEN_VALUES = [s.value for s in OPEN_STATUSES]


# ───────────────────────────── helpers ─────────────────────────────
def log_event(db: Session, report: Report, *, type: str, actor: User | None = None, role: str = "system",
              from_value: str | None = None, to_value: str | None = None, note: str | None = None,
              visibility: str = Visibility.PUBLIC.value) -> ReportEvent:
    ev = ReportEvent(report_id=report.id, actor_id=actor.id if actor else None, actor_role=role, type=type,
                     from_value=from_value, to_value=to_value, note=note, visibility=visibility)
    db.add(ev)
    report.events.append(ev)
    return ev


def get_by_public_id(db: Session, public_id: str) -> Report:
    report = db.scalar(select(Report).where(Report.public_id == public_id.strip().upper()))
    if report is None:
        raise not_found("Report")
    return report


def _department_id(db: Session, category: str) -> int | None:
    code = CATEGORY_DEPARTMENT[Category(category)]
    return db.scalar(select(Department.id).where(Department.code == code))


def sla_due(created_at: datetime, severity: int) -> datetime:
    return created_at + timedelta(hours=SLA_HOURS[severity])


def assign_public_id(report: Report) -> None:
    report.public_id = f"CL-{report.created_at.year}-{report.id:05d}"


# ───────────────────────────── citizen: create / support ─────────────────────────────
def _add_supporter(db: Session, report: Report, user: User) -> bool:
    if report.reporter_id == user.id or any(s.user_id == user.id for s in report.supporters):
        return False
    report.supporters.append(ReportSupporter(report_id=report.id, user_id=user.id))
    log_event(db, report, type="supporter_added", role=Role.CITIZEN.value)
    return True


def support_report(db: Session, report: Report, user: User) -> Report:
    if report.status not in OPEN_VALUES:
        raise conflict("This report is already closed.")
    if report.reporter_id == user.id:
        raise conflict("You filed this report, so you are already counted.")
    if not _add_supporter(db, report, user):
        raise conflict("You already support this report.")
    priority.refresh(report)
    db.commit()
    return report


def withdraw_support(db: Session, report: Report, user: User) -> Report:
    link = next((s for s in report.supporters if s.user_id == user.id), None)
    if link is None:
        raise conflict("You are not supporting this report.")
    report.supporters.remove(link)
    log_event(db, report, type="supporter_removed", role=Role.CITIZEN.value)
    priority.refresh(report)
    db.commit()
    return report


def create_from_draft(db: Session, settings: Settings, user: User, payload: ConfirmIn) -> tuple[str, Report]:
    draft = db.get(AnalysisDraft, payload.draft_id)
    if draft is None or draft.user_id != user.id or draft.consumed_at is not None:
        raise not_found("Draft")
    if draft.expires_at < utcnow():
        raise AppError(410, "draft_expired", "This draft expired. Please submit the photo again.")

    if payload.decision == "support_existing":
        if not payload.existing_public_id:
            raise AppError(422, "validation_error", "existing_public_id is required to support a report.")
        target = get_by_public_id(db, payload.existing_public_id)
        support_report(db, target, user)
        uploads.delete_image(settings.upload_dir, draft.image_path)
        draft.consumed_at, draft.image_path = utcnow(), None
        db.commit()
        return "supported", target

    va = VisionAnalysis.model_validate(draft.analysis) if draft.analysis else None
    if va is None and payload.category is None:
        raise AppError(422, "category_required", "Choose a category, because no AI assessment is available.")
    if va and not va.is_civic_issue and not payload.confirm_not_civic:
        raise AppError(422, "not_a_civic_issue",
                       va.rejection_reason or "The AI could not find a civic issue in this submission.",
                       {"can_confirm": True})

    category = (payload.category.value if payload.category else va.category.value)
    cat_source = (Source.AI if va and category == va.category.value else Source.CITIZEN).value
    severity, sev_source = (va.severity, Source.AI) if va else (3, Source.DEFAULT)
    now = utcnow()

    report = Report(
        reporter_id=user.id, note_original=draft.note, lat=draft.lat, lng=draft.lng,
        address_text=draft.address_text, location_tags=list(draft.location_tags or []),
        category=category, category_source=cat_source, severity=severity, severity_source=sev_source.value,
        status=Status.SUBMITTED.value, department_id=_department_id(db, category), created_at=now,
        summary=((va.note_summary_en or va.visual_description_en) if va else draft.note)[:400],
        embedding=draft.embedding, embedding_model=draft.embedding_model, sla_due_at=sla_due(now, severity))
    db.add(report)
    db.flush()
    assign_public_id(report)
    db.flush()  # persist the public id before any refresh() reloads the row
    if va:
        db.add(ReportAnalysis(report_id=report.id, provenance=draft.provenance, model_name=draft.model_name,
                              result=draft.analysis, latency_ms=draft.latency_ms))
    if draft.image_path:
        report.image_path = uploads.move_image(settings.upload_dir, draft.image_path, "reports")
    db.flush()  # autoflush is off: persist the analysis row and image path before refresh() reloads relations
    db.refresh(report)
    log_event(db, report, type="created", actor=user, role=Role.CITIZEN.value, to_value=Status.SUBMITTED.value)
    if cat_source == Source.CITIZEN.value and va:
        log_event(db, report, type="category_changed", actor=user, role=Role.CITIZEN.value,
                  from_value=va.category.value, to_value=category,
                  note="Citizen chose a different category than the AI suggestion.")
    priority.refresh(report)
    draft.consumed_at, draft.image_path = now, None
    db.commit()
    return "created", report


# ───────────────────────────── officer actions ─────────────────────────────
def transition_status(db: Session, report: Report, officer: User, new_status: Status, note: str | None) -> Report:
    current = Status(report.status)
    if new_status == Status.DUPLICATE:
        raise conflict("Use the merge action to mark a report as a duplicate.")
    if new_status not in STATUS_TRANSITIONS[current]:
        raise conflict(f"A report cannot move from '{current.value}' to '{new_status.value}'.",
                       {"allowed": sorted(s.value for s in STATUS_TRANSITIONS[current])})
    if new_status in (Status.RESOLVED, Status.REJECTED) and not (note and note.strip()):
        raise AppError(422, "note_required", "Add a short note explaining the outcome — the citizen will see it.")
    if new_status == Status.ASSIGNED and not report.assigned_to_id:
        raise AppError(422, "assignee_required", "Assign an officer before setting the status to assigned.")
    report.status = new_status.value
    report.resolved_at = utcnow() if new_status == Status.RESOLVED else None
    log_event(db, report, type="status_changed", actor=officer, role=Role.OFFICER.value,
              from_value=current.value, to_value=new_status.value, note=note)
    priority.refresh(report)
    db.commit()
    return report


def assign(db: Session, report: Report, officer: User, assignee_id: int | None, note: str | None) -> Report:
    if report.status not in OPEN_VALUES:
        raise conflict("Closed reports cannot be reassigned. Reopen the report first.")
    assignee = None
    if assignee_id is not None:
        assignee = db.get(User, assignee_id)
        if assignee is None or assignee.role != Role.OFFICER or not assignee.is_active:
            raise AppError(422, "validation_error", "The selected assignee is not an active officer.")
    old = report.assignee.full_name if report.assignee else None
    report.assigned_to_id = assignee.id if assignee else None
    db.flush()
    db.refresh(report)
    log_event(db, report, type="assigned", actor=officer, role=Role.OFFICER.value, from_value=old,
              to_value=assignee.full_name if assignee else None, note=note)
    if assignee and report.status in (Status.SUBMITTED.value, Status.ACKNOWLEDGED.value):
        log_event(db, report, type="status_changed", actor=officer, role=Role.OFFICER.value,
                  from_value=report.status, to_value=Status.ASSIGNED.value)
        report.status = Status.ASSIGNED.value
    elif not assignee and report.status == Status.ASSIGNED.value:
        log_event(db, report, type="status_changed", actor=officer, role=Role.OFFICER.value,
                  from_value=report.status, to_value=Status.ACKNOWLEDGED.value)
        report.status = Status.ACKNOWLEDGED.value
    db.commit()
    return report


def change_category(db: Session, report: Report, officer: User, category: Category, note: str | None) -> Report:
    if report.category == category.value:
        raise conflict("The report already has this category.")
    old = report.category
    report.category, report.category_source = category.value, Source.OFFICER.value
    report.department_id = _department_id(db, category.value)
    log_event(db, report, type="category_changed", actor=officer, role=Role.OFFICER.value,
              from_value=old, to_value=category.value, note=note or "Re-routed to the correct department.")
    db.commit()
    db.refresh(report)
    return report


def change_severity(db: Session, report: Report, officer: User, severity: int, note: str) -> Report:
    if report.severity == severity:
        raise conflict("The report already has this severity.")
    old = report.severity
    report.severity, report.severity_source = severity, Source.OFFICER.value
    report.sla_due_at = sla_due(report.created_at, severity)
    log_event(db, report, type="severity_changed", actor=officer, role=Role.OFFICER.value,
              from_value=str(old), to_value=str(severity), note=note)
    priority.refresh(report)
    db.commit()
    return report


def set_priority_override(db: Session, report: Report, officer: User, level: str | None, note: str | None) -> Report:
    if level and not (note and note.strip()):
        raise AppError(422, "note_required", "Explain why the priority is being overridden.")
    old = report.priority_override
    report.priority_override = level
    log_event(db, report, type="priority_override", actor=officer, role=Role.OFFICER.value,
              from_value=old, to_value=level, note=note, visibility=Visibility.INTERNAL.value)
    priority.refresh(report)
    db.commit()
    return report


def add_note(db: Session, report: Report, officer: User, note: str, visibility: Visibility) -> Report:
    log_event(db, report, type="note", actor=officer, role=Role.OFFICER.value, note=note, visibility=visibility.value)
    db.commit()
    return report


def merge(db: Session, report: Report, into: Report, officer: User, note: str | None) -> Report:
    if report.id == into.id:
        raise conflict("A report cannot be merged into itself.")
    if report.status not in OPEN_VALUES or into.status not in OPEN_VALUES:
        raise conflict("Only open reports can be merged.")
    people = {report.reporter_id, *[s.user_id for s in report.supporters]} - {into.reporter_id}
    existing = {s.user_id for s in into.supporters}
    for uid in people - existing:
        into.supporters.append(ReportSupporter(report_id=into.id, user_id=uid))
    old_status = report.status
    report.status, report.duplicate_of_id = Status.DUPLICATE.value, into.id
    log_event(db, report, type="merged_duplicate", actor=officer, role=Role.OFFICER.value,
              from_value=old_status, to_value=into.public_id,
              note=note or f"Merged into {into.public_id}.")
    log_event(db, into, type="duplicate_merged_in", actor=officer, role=Role.OFFICER.value,
              from_value=report.public_id, note=f"{report.public_id} was merged into this report.",
              visibility=Visibility.INTERNAL.value)
    priority.refresh(report)
    priority.refresh(into)
    db.commit()
    return report


# ───────────────────────────── queries ─────────────────────────────
def _apply_common_filters(stmt, *, category=None, min_severity=None, q=None):
    if category:
        stmt = stmt.where(Report.category == category)
    if min_severity:
        stmt = stmt.where(Report.severity >= min_severity)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Report.public_id.ilike(like), Report.summary.ilike(like),
                              Report.address_text.ilike(like)))
    return stmt


def public_list(db: Session, *, statuses: list[str] | None, category: str | None, min_severity: int | None,
                q: str | None, limit: int) -> list[Report]:
    wanted = statuses or [*OPEN_VALUES, Status.RESOLVED.value]
    wanted = [s for s in wanted if s not in (Status.REJECTED.value, Status.DUPLICATE.value)]
    stmt = select(Report).where(Report.status.in_(wanted))
    stmt = _apply_common_filters(stmt, category=category, min_severity=min_severity, q=q)
    stmt = stmt.order_by(Report.created_at.desc()).limit(limit)
    return list(db.scalars(stmt).unique())


def mine(db: Session, user: User) -> list[tuple[Report, str]]:
    own = db.scalars(select(Report).where(Report.reporter_id == user.id)).unique().all()
    sup = db.scalars(select(Report).join(ReportSupporter, ReportSupporter.report_id == Report.id)
                     .where(ReportSupporter.user_id == user.id)).unique().all()
    rows = [(r, "reporter") for r in own] + [(r, "supporter") for r in sup]
    return sorted(rows, key=lambda x: x[0].created_at, reverse=True)


def officer_queue(db: Session, officer: User, *, status: str | None, category: str | None,
                  department: str | None, min_severity: int | None, assignee: str | None, q: str | None,
                  sla: str | None, sort: str, page: int, page_size: int) -> tuple[list[Report], int]:
    stmt = select(Report)
    if status == "open" or not status:
        stmt = stmt.where(Report.status.in_(OPEN_VALUES))
    elif status != "all":
        stmt = stmt.where(Report.status.in_([s.strip() for s in status.split(",")]))
    if department:
        stmt = stmt.join(Department, Department.id == Report.department_id).where(Department.code == department)
    if assignee == "me":
        stmt = stmt.where(Report.assigned_to_id == officer.id)
    elif assignee == "unassigned":
        stmt = stmt.where(Report.assigned_to_id.is_(None))
    elif assignee and assignee.isdigit():
        stmt = stmt.where(Report.assigned_to_id == int(assignee))
    if sla == "breached":
        stmt = stmt.where(Report.sla_due_at < utcnow(), Report.status.in_(OPEN_VALUES))
    stmt = _apply_common_filters(stmt, category=category, min_severity=min_severity, q=q)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    order = {"newest": [Report.created_at.desc()], "sla": [Report.sla_due_at.asc()],
             "priority": [Report.priority_score.desc(), Report.created_at.asc()]}.get(sort, [Report.priority_score.desc()])
    rows = db.scalars(stmt.order_by(*order).offset((page - 1) * page_size).limit(page_size)).unique().all()
    return list(rows), total


def refresh_open_priorities(db: Session) -> int:
    """Age changes the score over time, so open reports are re-scored periodically."""
    reports = db.scalars(select(Report).where(Report.status.in_(OPEN_VALUES))).unique().all()
    for r in reports:
        priority.refresh(r)
    db.commit()
    return len(reports)
