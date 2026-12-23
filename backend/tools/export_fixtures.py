"""Dev tool: dumps REAL API responses (mock AI mode, seeded demo data) as JSON fixtures for the frontend tests.

    python tools/export_fixtures.py ../frontend/src/test/fixtures
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import ANCHOR_SUMMARY, DEMO_DOMAIN, seed_demo  # noqa: E402


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    s = Settings(app_env="test", secret_key="fixture-secret-fixture-secret-123456", ai_mode="mock", _env_file=None,
                 database_url=f"sqlite:///{(tmp / 'f.db').as_posix()}", upload_dir=tmp / "up")
    app = create_app(s)
    with TestClient(app) as c:
        with app.state.session_factory() as db:
            seed_demo(db, s, app.state.ai)
        pwd = s.demo_password.get_secret_value()

        def login(email):
            r = c.post("/api/auth/login", json={"email": email, "password": pwd}).json()
            return {"Authorization": f"Bearer {r['access_token']}"}, r

        cit, cit_login = login(f"citizen@{DEMO_DOMAIN}")
        off, off_login = login(f"officer.roads@{DEMO_DOMAIN}")
        dump = lambda name, data: (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

        dump("meta", c.get("/api/meta").json())
        dump("publicStats", c.get("/api/stats/public").json())
        pub = c.get("/api/reports/public?limit=25").json()
        dump("publicReports", pub)
        dump("login", cit_login)
        pid = next(i["public_id"] for i in pub["items"] if i["status"] == "assigned")
        dump("reportCitizen", c.get(f"/api/reports/{pid}", headers=cit).json())
        dump("reportOfficer", c.get(f"/api/reports/{pid}", headers=off).json())
        dump("queue", c.get("/api/officer/queue?page_size=6", headers=off).json())
        dump("officers", c.get("/api/officer/officers", headers=off).json())
        dump("analytics", c.get("/api/officer/analytics?days=30", headers=off).json())
        dump("brief", c.post("/api/officer/brief", json={"days": 30, "language": "en"}, headers=off).json())

        buf = io.BytesIO()
        Image.new("RGB", (320, 240), (110, 90, 70)).save(buf, "JPEG")
        files = lambda: {"image": ("p.jpg", buf.getvalue(), "image/jpeg")}
        data = {"note": ANCHOR_SUMMARY, "lat": str(s.demo_center_lat), "lng": str(s.demo_center_lng), "address_text": "Market Road Junction"}
        d = c.post("/api/reports/drafts", data=data, files=files(), headers=cit).json()
        dump("draftWithDuplicate", d)
        d2 = c.post("/api/reports/drafts", data={**data, "run_ai": "false", "lat": str(s.demo_center_lat + 0.02)}, headers=cit).json()
        dump("draftNoAi", d2)
        created = c.post("/api/reports", json={"draft_id": d2["id"], "category": "garbage_overflow"}, headers=cit)
        dump("confirmCreated", created.json())
    print("fixtures written to", out)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "fixtures"))
