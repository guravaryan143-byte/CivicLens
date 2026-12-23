from pathlib import Path

from sqlalchemy import select

from app.ai.mock_provider import MockProvider
from app.models import Report, ReportAnalysis
from app.seed import ANCHOR_SUMMARY, DEMO_DOMAIN, seed_demo, wipe_demo
from tests.conftest import CENTER, PASSWORD, register

DOC = Path(__file__).resolve().parents[2] / "docs" / "API.md"


def seed(app, settings, embed=True):
    with app.state.session_factory() as db:
        return seed_demo(db, settings, MockProvider(settings), embed=embed)


def test_demo_data_is_labelled_and_never_claims_to_be_ai(app, client, settings):
    info = seed(app, settings)
    assert info["reports"] >= 30 and info["embedded"] == info["reports"]
    with app.state.session_factory() as db:
        reports = db.scalars(select(Report)).unique().all()
        analyses = db.scalars(select(ReportAnalysis)).all()
    assert all(r.is_demo for r in reports)
    assert {a.provenance for a in analyses} == {"demo_seed"}
    assert all(a.result["demo_notice"] and "Sample text" in a.result["category_reasoning_en"] for a in analyses)
    assert all(r.public_id and r.public_id.startswith("CL-") for r in reports)
    assert client.get("/api/meta").json()["demo_data_present"] is True
    stats = client.get("/api/stats/public").json()
    assert stats["all_demo"] is True and stats["open"] > 0 and stats["resolved"] > 0
    item = client.get("/api/reports/public").json()["items"][0]
    assert item["is_demo"] is True and item["ai"]["provenance"] == "demo_seed"


def test_demo_dataset_is_rich_enough_to_demonstrate_every_feature(app, client, settings):
    seed(app, settings)
    login = client.post("/api/auth/login", json={"email": f"officer.roads@{DEMO_DOMAIN}", "password": settings.demo_password.get_secret_value()})
    assert login.status_code == 200 and login.json()["user"]["role"] == "officer"
    off = {"Authorization": f"Bearer {login.json()['access_token']}"}
    a = client.get("/api/officer/analytics?days=30", headers=off).json()
    assert len(a["hotspots"]) >= 3 and a["sla"]["breached_open"] >= 1
    statuses = {s["status"] for s in a["by_status"]}
    assert {"submitted", "resolved"} <= statuses and len({c["category"] for c in a["by_category"]}) >= 5
    q = client.get("/api/officer/queue?status=all&page_size=100", headers=off).json()
    assert q["total"] >= 30 and len({i["severity"] for i in q["items"]}) >= 4
    # one-line, real-world check of the duplicate-detection walkthrough documented in the README
    cit = register(client, "walkthrough@example.com")
    d = client.post("/api/reports/drafts", data={"note": ANCHOR_SUMMARY, "lat": str(settings.demo_center_lat), "lng": str(settings.demo_center_lng),
                                                  "address_text": "Market Road Junction"}, headers=cit).json()
    assert d["duplicates"] and d["duplicates"][0]["verdict"] == "likely_duplicate"
    assert d["duplicates"][0]["report"]["is_demo"] is True


def test_seed_is_repeatable_and_removable(app, client, settings):
    first = seed(app, settings)
    second = seed(app, settings)
    assert second["removed"] == first["reports"] and second["reports"] == first["reports"]
    with app.state.session_factory() as db:
        assert wipe_demo(db) == first["reports"]
        db.commit()
    assert client.get("/api/stats/public").json()["total"] == 0


def test_every_endpoint_is_documented_in_api_md(app):
    text = DOC.read_text(encoding="utf-8")
    missing = []
    for path, ops in app.openapi()["paths"].items():
        for method in ops:
            if path not in text:
                missing.append(f"{method.upper()} {path}")
    assert not missing, f"Undocumented endpoints in docs/API.md: {missing}"


def test_root_and_api_health_and_database_readiness(app, client):
    assert client.get("/health").status_code == 200
    assert client.get("/health").json()["database"] == "connected"
    assert client.get("/api/health").status_code == 200
    assert client.get("/health/db").status_code == 200
    assert client.get("/api/health/db").json() == {"status": "ok", "database": "connected"}


def test_documentation_routes_and_openapi_security_scheme(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200
    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    schema = openapi.json()
    assert schema["openapi"].startswith("3.")
    assert "/health" in schema["paths"]
    assert "/api/reports/public" in schema["paths"]
    assert schema["components"]["securitySchemes"]["BearerAuth"]["scheme"] == "bearer"
