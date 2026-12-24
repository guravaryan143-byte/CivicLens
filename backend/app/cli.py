"""Command line tools:  python -m app.cli <command>"""
from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from .ai.base import AIConfigError, AIProviderError
from .ai.factory import build_provider
from .config import Settings
from .db import Base, make_engine, make_session_factory
from .enums import Role
from .main import ensure_departments
from .models import Department, User
from .security import hash_password, validate_password_strength


def _boot(settings: Settings):
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    sf = make_session_factory(engine)
    ensure_departments(sf)
    return sf


def cmd_seed(settings: Settings, args) -> int:
    from .seed import DEMO_DOMAIN, seed_demo

    if settings.app_env == "production" and not args.force:
        print("Refusing to seed demo data in production (use --force to override).")
        return 1
    try:
        ai = build_provider(settings)
    except AIConfigError as exc:
        print(f"AI not available ({exc})\nContinuing without embeddings.")
        ai = None
    sf = _boot(settings)
    with sf() as db:
        info = seed_demo(db, settings, ai, embed=not args.no_embed)
    print(f"Seeded {info['reports']} DEMO reports ({info['removed']} older demo reports replaced).")
    print(f"Embeddings stored: {info['embedded']}" + (f"  (stopped: {info['embed_error']})" if info["embed_error"] else ""))
    print(f"Demo officer login:  officer.roads@{DEMO_DOMAIN}  /  password from DEMO_PASSWORD")
    print(f"Demo citizen login:  citizen@{DEMO_DOMAIN}  /  password from DEMO_PASSWORD")
    return 0


def cmd_unseed(settings: Settings, args) -> int:
    from .seed import wipe_demo

    sf = _boot(settings)
    with sf() as db:
        n = wipe_demo(db)
        db.commit()
    print(f"Removed {n} demo reports.")
    return 0


def cmd_create_officer(settings: Settings, args) -> int:
    validate_password_strength(args.password)
    sf = _boot(settings)
    with sf() as db:
        dept = db.scalar(select(Department).where(Department.code == args.department))
        if dept is None:
            print("Unknown department. Choose one of: " + ", ".join(d.code for d in db.scalars(select(Department))))
            return 1
        email = args.email.strip().lower()
        if db.scalar(select(User).where(User.email == email)):
            print("A user with this email already exists.")
            return 1
        db.add(User(email=email, full_name=args.name, password_hash=hash_password(args.password),
                    role=Role.OFFICER.value, department_id=dept.id))
        db.commit()
    print(f"Officer {email} created in department '{args.department}'.")
    return 0


def cmd_check_ai(settings: Settings, args) -> int:
    try:
        ai = build_provider(settings)
    except AIConfigError as exc:
        print(f"[FAIL] {exc}")
        return 1
    d = ai.describe()
    print(f"AI mode: {d['mode']} | provider: {d['provider']} | model setting: {d['model']}")
    if ai.mode == "mock":
        print("Mock mode has nothing to verify against Gemini. Set AI_MODE=live to test the real API.")
        return 0
    from .services.uploads import process_image

    image = None
    if args.image:
        with open(args.image, "rb") as fh:
            image = process_image(fh.read()).data
        print(f"Using photo: {args.image}")
    ok = True
    try:
        print("Models usable with this key (newest first):", ", ".join(ai.candidate_models()))
        res = ai.analyze_report(image_bytes=image, output_language=args.language,
                                note=args.note, location_hint="Test location")
        a = res.data
        print(f"[OK] Vision/NLP  model={res.model_name}  {res.latency_ms} ms  provenance={res.provenance}")
        print(f"   civic issue: {a.is_civic_issue} | category: {a.category.value} ({a.category_confidence:.2f}) | severity: {a.severity}")
        print(f"   reasoning (en): {a.category_reasoning_en}")
        if a.category_reasoning_local:
            print(f"   reasoning ({args.language}): {a.category_reasoning_local}")
        print(f"   note summary: {a.note_summary_en}")
    except AIProviderError as err:
        ok = False
        print(f"[FAIL] Vision/NLP failed [{err.code}]: {err.message}")
    try:
        emb = ai.embed_text(args.note)
        print(f"[OK] Embeddings  model={emb.model_name}  dimensions={len(emb.vector)}")
    except AIProviderError as err:
        ok = False
        print(f"[FAIL] Embeddings failed [{err.code}]: {err.message}")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli", description="CivicLens maintenance commands")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seed", help="load labelled DEMO data")
    s.add_argument("--no-embed", action="store_true", help="skip embedding the demo reports")
    s.add_argument("--force", action="store_true")
    sub.add_parser("unseed", help="remove all demo reports")
    o = sub.add_parser("create-officer", help="create an officer account")
    o.add_argument("--email", required=True)
    o.add_argument("--name", required=True)
    o.add_argument("--department", required=True, help="roads|waste|lighting|drainage|water|general")
    o.add_argument("--password", required=True)
    c = sub.add_parser("check-ai", help="verify the live Gemini connection")
    c.add_argument("--image", help="optional path to a photo to test vision")
    c.add_argument("--language", default="en", choices=["en", "hi", "mr"])
    c.add_argument("--note", default="Large pothole on the main road near the bus stop; two-wheelers swerve to avoid it.")
    args = p.parse_args(argv)
    settings = Settings()
    return {"seed": cmd_seed, "unseed": cmd_unseed, "create-officer": cmd_create_officer,
            "check-ai": cmd_check_ai}[args.cmd](settings, args)


if __name__ == "__main__":
    sys.exit(main())
