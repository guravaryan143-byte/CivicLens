"""Demo data. Every record is flagged is_demo=True and its analysis provenance is `demo_seed`.

The assessments below are hand-written sample text — they are NOT outputs of an AI model and the UI says so.
"""
from __future__ import annotations

import math
import random
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .ai.base import AIProvider, AIProviderError
from .config import Settings
from .enums import (CATEGORY_DEPARTMENT, SLA_HOURS, Category, Provenance, Role, Source, Status)
from .models import Department, Report, ReportAnalysis, ReportEvent, ReportSupporter, User, utcnow
from .security import hash_password
from .services import duplicates, priority
from .services.reports import assign_public_id, sla_due

DEMO_DOMAIN = "civiclens.demo"
DEMO_OFFICERS = [("roads", "Rahul Deshmukh"), ("waste", "Sunita Kamble"), ("lighting", "Imran Shaikh"),
                 ("drainage", "Priya Nair"), ("water", "Vikram Joshi")]
DEMO_CITIZENS = [("citizen", "Demo Citizen"), ("asha.patil", "Asha Patil"), ("rohit.kulkarni", "Rohit Kulkarni"),
                 ("meera.iyer", "Meera Iyer"), ("farhan.khan", "Farhan Khan"), ("sneha.more", "Sneha More")]

# (label, north offset m, east offset m, relative category weights)
ZONES = [
    ("Market Road Junction", 0, 0, {"pothole": 4, "garbage_overflow": 3, "waterlogging": 2}),
    ("Station Approach", 900, 400, {"streetlight_outage": 4, "damaged_infrastructure": 3, "garbage_overflow": 2}),
    ("Lakeview Colony", -800, 700, {"water_leakage": 4, "sewage_overflow": 3, "pothole": 1}),
    ("School Lane", 300, -900, {"pothole": 3, "streetlight_outage": 2, "waterlogging": 3}),
    ("Industrial Estate Road", -1200, -600, {"garbage_overflow": 4, "sewage_overflow": 2, "pothole": 2}),
]
SUMMARIES = {
    "pothole": ["Deep pothole with broken edges on the carriageway; two-wheelers swerve to avoid it.",
                "Cluster of potholes after the recent rain, one is wider than a tyre.",
                "Road surface caved in near the kerb, partly hidden by water."],
    "garbage_overflow": ["Community bins overflowing, waste spilling onto the road.",
                         "Uncollected garbage piled near the corner for several days.",
                         "Construction debris and household waste dumped beside the footpath."],
    "streetlight_outage": ["Three consecutive streetlights are not working; the stretch is dark at night.",
                           "Streetlight pole leaning with the lamp hanging loose.",
                           "Lamp flickers and switches off after a few minutes."],
    "waterlogging": ["Water stands on the road after light rain and blocks the pedestrian crossing.",
                     "Stagnant water in a low patch; mosquitoes breeding nearby.",
                     "Drain inlet blocked, the junction floods for hours."],
    "water_leakage": ["Drinking-water pipe leaking at a joint; clean water running into the gutter.",
                      "Burst pipeline, a puddle spreads across the lane.",
                      "Slow continuous leak from the valve chamber."],
    "sewage_overflow": ["Sewer line overflowing onto the road; strong smell.",
                        "Open manhole cover missing at the roadside.",
                        "Drain choked and overflowing near the shops."],
    "damaged_infrastructure": ["Footpath slabs broken and uneven; difficult for the elderly.",
                               "Pedestrian railing bent and partly missing.",
                               "Road sign fallen and lying on the pavement."],
    "other": ["Stray cattle block the lane regularly."],
}
CAT_REASON = {
    "pothole": "Sample text: a cavity with broken edges in the road surface matches the pothole category.",
    "garbage_overflow": "Sample text: waste piled beyond the bin matches garbage overflow.",
    "streetlight_outage": "Sample text: an unlit or damaged lamp matches streetlight outage.",
    "waterlogging": "Sample text: standing water on the road surface matches waterlogging.",
    "water_leakage": "Sample text: clean water escaping from a pipe matches water leakage.",
    "sewage_overflow": "Sample text: foul liquid or an open manhole matches sewage overflow.",
    "damaged_infrastructure": "Sample text: broken footpath or street furniture matches damaged infrastructure.",
    "other": "Sample text: a civic issue that fits none of the standard categories.",
}
SEV_REASON = {
    1: "Sample text: cosmetic issue with no safety risk.",
    2: "Sample text: minor inconvenience with low risk.",
    3: "Sample text: moderate disruption with a small risk of injury or nuisance.",
    4: "Sample text: clear risk of injury or illness for passers-by.",
    5: "Sample text: immediate danger to life; urgent response needed.",
}
HAZARDS = {"pothole": ["traffic_accident_risk"], "garbage_overflow": ["health_hazard"],
           "streetlight_outage": ["pedestrian_injury_risk"], "waterlogging": ["flooding_risk", "health_hazard"],
           "water_leakage": ["environmental_damage"], "sewage_overflow": ["health_hazard"],
           "damaged_infrastructure": ["pedestrian_injury_risk", "blocked_access"], "other": []}
TAGS = [[], [], [], ["main_road"], ["school"], ["crowded_area"], ["residential"], ["hospital"]]
ANCHOR_SUMMARY = SUMMARIES["pothole"][0]  # first seeded report; used in the README duplicate-detection walkthrough


def _offset(lat: float, lng: float, north_m: float, east_m: float) -> tuple[float, float]:
    return lat + north_m / 111_320, lng + east_m / (111_320 * math.cos(math.radians(lat)))


def wipe_demo(db: Session) -> int:
    ids = db.scalars(select(Report.id).where(Report.is_demo.is_(True))).all()
    for r in db.scalars(select(Report).where(Report.is_demo.is_(True))).unique().all():
        db.delete(r)
    db.flush()
    return len(ids)


def _ensure_users(db: Session, settings: Settings) -> tuple[list[User], list[User]]:
    pwd = hash_password(settings.demo_password.get_secret_value())
    dept = {d.code: d.id for d in db.scalars(select(Department))}

    def get_or_create(local: str, name: str, role: str, dept_code: str | None = None) -> User:
        email = f"{local}@{DEMO_DOMAIN}" if role == Role.CITIZEN else f"officer.{local}@{DEMO_DOMAIN}"
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(email=email, full_name=name, password_hash=pwd, role=role, is_demo=True,
                        department_id=dept.get(dept_code) if dept_code else None)
            db.add(user)
        else:
            user.password_hash = pwd
        return user

    officers = [get_or_create(code, name, Role.OFFICER.value, code) for code, name in DEMO_OFFICERS]
    citizens = [get_or_create(local, name, Role.CITIZEN.value) for local, name in DEMO_CITIZENS]
    db.flush()
    return officers, citizens


def seed_demo(db: Session, settings: Settings, ai: AIProvider | None = None, embed: bool = True) -> dict:
    rng = random.Random(2026)
    removed = wipe_demo(db)
    officers, citizens = _ensure_users(db, settings)
    by_dept = {o.department.code: o for o in officers}
    now = utcnow()
    created: list[Report] = []
    first = True

    for label, north, east, weights in ZONES:
        zlat, zlng = _offset(settings.demo_center_lat, settings.demo_center_lng, north, east)
        n = sum(weights.values()) + 1
        cats = rng.choices(list(weights), weights=list(weights.values()), k=n)
        for i, cat in enumerate(cats):
            if first:  # deterministic anchor for the duplicate-detection demo
                cat, lat, lng, summary, sev, age_days = "pothole", zlat, zlng, ANCHOR_SUMMARY, 4, 3.0
                first = False
            else:
                lat, lng = _offset(zlat, zlng, rng.uniform(-110, 110), rng.uniform(-110, 110))
                summary = rng.choice(SUMMARIES[cat])
                sev = rng.choices([1, 2, 3, 4, 5], weights=[1, 3, 5, 4, 1])[0]
                age_days = rng.uniform(0.3, 28)
            created_at = now - timedelta(days=age_days)
            resolved = age_days > 6 and rng.random() < 0.55
            if resolved:
                status = Status.RESOLVED
            else:
                status = rng.choice([Status.SUBMITTED, Status.ACKNOWLEDGED, Status.ASSIGNED, Status.IN_PROGRESS])
            officer = by_dept[CATEGORY_DEPARTMENT[Category(cat)]] if CATEGORY_DEPARTMENT[Category(cat)] in by_dept else officers[0]
            reporter = rng.choice(citizens)
            dept_id = db.scalar(select(Department.id).where(Department.code == CATEGORY_DEPARTMENT[Category(cat)]))

            rep = Report(
                reporter_id=reporter.id, is_demo=True, note_original=summary, summary=summary, lat=lat, lng=lng,
                address_text=label, location_tags=list(rng.choice(TAGS)), category=cat,
                category_source=Source.DEMO_SEED.value, severity=sev, severity_source=Source.DEMO_SEED.value,
                status=status.value, department_id=dept_id, created_at=created_at,
                assigned_to_id=officer.id if status in (Status.ASSIGNED, Status.IN_PROGRESS, Status.RESOLVED) else None,
                sla_due_at=sla_due(created_at, sev))
            db.add(rep)
            db.flush()
            assign_public_id(rep)
            db.flush()
            db.add(ReportAnalysis(report_id=rep.id, provenance=Provenance.DEMO_SEED.value, model_name="demo-seed",
                                  latency_ms=0, result={
                "is_civic_issue": True, "rejection_reason": "", "evidence": "note_only",
                "category": cat, "category_confidence": None, "severity": sev,
                "category_reasoning_en": CAT_REASON[cat], "severity_reasoning_en": SEV_REASON[sev],
                "category_reasoning_local": "", "severity_reasoning_local": "",
                "hazards": HAZARDS[cat], "visual_description_en": "", "note_summary_en": summary,
                "detected_language": "en", "complaint_subject_en": "", "complaint_body_en": "",
                "demo_notice": "Hand-written sample text, not produced by an AI model."}))
            db.flush()
            db.refresh(rep)

            def ev(type_, at, actor=None, role="system", frm=None, to=None, note=None):
                db.add(ReportEvent(report_id=rep.id, actor_id=actor.id if actor else None, actor_role=role,
                                   type=type_, from_value=frm, to_value=to, note=note, created_at=at))

            ev("created", created_at, reporter, "citizen", to="submitted")
            t = created_at + timedelta(hours=rng.uniform(1, 6))
            if status != Status.SUBMITTED:
                ev("status_changed", t, officer, "officer", "submitted", "acknowledged")
            if status in (Status.ASSIGNED, Status.IN_PROGRESS, Status.RESOLVED):
                ev("assigned", t + timedelta(hours=1), officer, "officer", None, officer.full_name)
                ev("status_changed", t + timedelta(hours=1), officer, "officer", "acknowledged", "assigned")
            if status in (Status.IN_PROGRESS, Status.RESOLVED):
                ev("status_changed", t + timedelta(hours=20), officer, "officer", "assigned", "in_progress",
                   "Crew dispatched to the location.")
            if status == Status.RESOLVED:
                span = min(SLA_HOURS[sev] * rng.uniform(0.5, 1.6), max(8.0, (age_days * 24) - 8))
                rep.resolved_at = created_at + timedelta(hours=span)
                ev("status_changed", rep.resolved_at, officer, "officer", "in_progress", "resolved",
                   "Repair completed and checked on site. (Demo note)")
            for sup in rng.sample([c for c in citizens if c.id != reporter.id], k=rng.choice([0, 0, 1, 2, 3, 4])):
                rep.supporters.append(ReportSupporter(report_id=rep.id, user_id=sup.id, created_at=created_at + timedelta(hours=8)))
                ev("supporter_added", created_at + timedelta(hours=8), None, "citizen")
            db.flush()
            db.refresh(rep)
            priority.refresh(rep)
            created.append(rep)

    embedded = 0
    embed_error = None
    if embed and ai is not None:
        for rep in created:
            try:
                emb = ai.embed_text(". ".join(p for p in (rep.summary, rep.address_text) if p))
            except AIProviderError as err:
                embed_error = err.message
                break
            rep.embedding, rep.embedding_model = duplicates.to_bytes(emb.vector), emb.model_name
            embedded += 1
    db.commit()
    return {"removed": removed, "reports": len(created), "officers": len(officers), "citizens": len(citizens),
            "embedded": embedded, "embed_error": embed_error}
