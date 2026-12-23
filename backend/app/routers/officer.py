from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..enums import Role
from ..models import User
from ..schemas import AssignIn, BriefIn, CategoryIn, MergeIn, NoteIn, PriorityIn, SeverityIn, StatusIn
from ..security import require_officer
from ..services import analytics, briefs
from ..services import reports as svc
from ..services.serializers import report_detail, report_summary

router = APIRouter(prefix="/officer", tags=["officer"])


@router.get("/queue")
def queue(
    status: str | None = Query(default="open", description="open | all | comma separated statuses"),
    category: str | None = None, department: str | None = None,
    min_severity: int | None = Query(default=None, ge=1, le=5),
    assignee: str | None = Query(default=None, description="me | unassigned | <officer id>"),
    q: str | None = Query(default=None, max_length=80), sla: str | None = Query(default=None, pattern="^breached$"),
    sort: str = Query(default="priority", pattern="^(priority|newest|sla)$"),
    page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100),
    officer: User = Depends(require_officer), db: Session = Depends(get_db),
):
    rows, total = svc.officer_queue(db, officer, status=status, category=category, department=department,
                                    min_severity=min_severity, assignee=assignee, q=q, sla=sla, sort=sort,
                                    page=page, page_size=page_size)
    return {"items": [report_summary(r, officer) for r in rows], "total": total, "page": page,
            "page_size": page_size}


@router.get("/officers")
def officers(officer: User = Depends(require_officer), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).where(User.role == Role.OFFICER.value, User.is_active.is_(True))
                      .order_by(User.full_name)).unique().all()
    return {"items": [{"id": u.id, "name": u.full_name, "department": u.department.code if u.department else None}
                      for u in rows]}


def _get(db: Session, public_id: str):
    return svc.get_by_public_id(db, public_id)


@router.post("/reports/{public_id}/status")
def set_status(public_id: str, payload: StatusIn, officer: User = Depends(require_officer),
               db: Session = Depends(get_db)):
    r = svc.transition_status(db, _get(db, public_id), officer, payload.status, payload.note)
    return report_detail(r, officer)


@router.post("/reports/{public_id}/assign")
def assign(public_id: str, payload: AssignIn, officer: User = Depends(require_officer),
           db: Session = Depends(get_db)):
    return report_detail(svc.assign(db, _get(db, public_id), officer, payload.officer_id, payload.note), officer)


@router.post("/reports/{public_id}/category")
def category(public_id: str, payload: CategoryIn, officer: User = Depends(require_officer),
             db: Session = Depends(get_db)):
    return report_detail(svc.change_category(db, _get(db, public_id), officer, payload.category, payload.note), officer)


@router.post("/reports/{public_id}/severity")
def severity(public_id: str, payload: SeverityIn, officer: User = Depends(require_officer),
             db: Session = Depends(get_db)):
    return report_detail(svc.change_severity(db, _get(db, public_id), officer, payload.severity, payload.note), officer)


@router.post("/reports/{public_id}/priority")
def priority_override(public_id: str, payload: PriorityIn, officer: User = Depends(require_officer),
                      db: Session = Depends(get_db)):
    level = payload.override_level.value if payload.override_level else None
    return report_detail(svc.set_priority_override(db, _get(db, public_id), officer, level, payload.note), officer)


@router.post("/reports/{public_id}/notes")
def add_note(public_id: str, payload: NoteIn, officer: User = Depends(require_officer),
             db: Session = Depends(get_db)):
    return report_detail(svc.add_note(db, _get(db, public_id), officer, payload.note, payload.visibility), officer)


@router.post("/reports/{public_id}/merge")
def merge(public_id: str, payload: MergeIn, officer: User = Depends(require_officer),
          db: Session = Depends(get_db)):
    into = svc.get_by_public_id(db, payload.into_public_id)
    return report_detail(svc.merge(db, _get(db, public_id), into, officer, payload.note), officer)


@router.get("/analytics")
def get_analytics(days: int = Query(default=30, ge=7, le=90), officer: User = Depends(require_officer),
                  db: Session = Depends(get_db)):
    return analytics.overview(db, days)


@router.post("/brief")
def create_brief(payload: BriefIn, request: Request, officer: User = Depends(require_officer),
                 db: Session = Depends(get_db)):
    request.app.state.limiters["briefs"].check(str(officer.id))
    return briefs.brief_out(briefs.generate(db, request.app.state.ai, officer, payload.days, payload.language.value))


@router.get("/brief/latest")
def latest_brief(officer: User = Depends(require_officer), db: Session = Depends(get_db)):
    b = briefs.latest(db)
    return {"brief": briefs.brief_out(b) if b else None}
