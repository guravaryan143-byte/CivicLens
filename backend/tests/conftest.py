from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from app.config import Settings
from app.main import create_app
from app.models import Department, User
from app.security import hash_password

PASSWORD = "Sup3rSecret!"
CENTER = (19.0760, 72.8777)


def make_settings(tmp_path: Path, **overrides) -> Settings:
    base = dict(app_env="test", secret_key="test-secret-key-test-secret-key-0123456789",
                database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}", upload_dir=tmp_path / "uploads",
                ai_mode="mock", _env_file=None)
    base.update(overrides)
    return Settings(**base)


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


def make_jpeg(size=(640, 480), color=(120, 90, 60), exif: bool = False, fmt="JPEG") -> bytes:
    img = Image.new("RGB", size, color)
    buf = io.BytesIO()
    if exif:
        ex = Image.Exif()
        ex[0x010F] = "TestCamera"
        ex[0x0131] = "TestSoftware"
        img.save(buf, format=fmt, exif=ex)
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


def register(client, email: str = "citizen@example.com", name: str = "Test Citizen", lang: str = "en") -> dict:
    r = client.post("/api/auth/register", json={"email": email, "full_name": name, "password": PASSWORD,
                                                 "preferred_language": lang})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_officer(app, client, email="officer@example.com", dept="roads", name="Officer One") -> dict:
    with app.state.session_factory() as db:
        d = db.scalar(select(Department).where(Department.code == dept))
        db.add(User(email=email, full_name=name, password_hash=hash_password(PASSWORD), role="officer",
                    department_id=d.id))
        db.commit()
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def submit_report(client, headers, *, note="Deep pothole near the market junction, very dangerous for bikes",
                  lat=CENTER[0], lng=CENTER[1], image=True, tags="", address="Market Road", run_ai=True,
                  category=None, locale="en"):
    files = {"image": ("p.jpg", make_jpeg(), "image/jpeg")} if image else None
    data = {"note": note, "lat": str(lat), "lng": str(lng), "address_text": address, "location_tags": tags,
            "locale": locale, "run_ai": "true" if run_ai else "false"}
    d = client.post("/api/reports/drafts", data=data, files=files, headers=headers)
    assert d.status_code == 201, d.text
    body = {"draft_id": d.json()["id"], "decision": "create"}
    if category:
        body["category"] = category
    r = client.post("/api/reports", json=body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["report"]
