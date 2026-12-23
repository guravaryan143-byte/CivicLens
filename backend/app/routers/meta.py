from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import __version__
from ..db import get_db
from ..enums import (CATEGORY_DEPARTMENT, CATEGORY_LABELS, DEPARTMENTS, Category, Hazard, Language, LocationTag,
                     Status)
from ..models import Report
from ..services import analytics

router = APIRouter(tags=["meta"])


@router.get("/health")
def health(request: Request):
    try:
        with request.app.state.session_factory() as db:
            db.execute(select(1))
        return {"status": "ok", "version": __version__, "database": "connected"}
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "version": __version__, "database": "disconnected"},
        )


@router.get("/health/db", include_in_schema=True)
def health_db(request: Request):
    try:
        with request.app.state.session_factory() as db:
            db.execute(select(1))
        return {"status": "ok", "database": "connected"}
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "disconnected"},
        )


@router.get("/meta")
def meta(request: Request, db: Session = Depends(get_db)):
    s = request.app.state.settings
    demo = db.scalar(select(func.count()).select_from(Report).where(Report.is_demo.is_(True))) or 0
    return {
        "app": "CivicLens", "version": __version__, "environment": s.app_env,
        "ai": request.app.state.ai.describe(),
        "categories": [{"code": c.value, "label": CATEGORY_LABELS[c], "department": CATEGORY_DEPARTMENT[c]}
                       for c in Category],
        "departments": DEPARTMENTS, "statuses": [x.value for x in Status],
        "hazards": [h.value for h in Hazard], "location_tags": [t.value for t in LocationTag],
        "languages": [l.value for l in Language],
        "limits": {"max_upload_mb": s.max_upload_mb, "note_max_chars": 1000, "duplicate_radius_m": s.duplicate_radius_m},
        "demo_data_present": demo > 0,
    }


@router.get("/stats/public")
def public_stats(db: Session = Depends(get_db)):
    return analytics.public_stats(db)
