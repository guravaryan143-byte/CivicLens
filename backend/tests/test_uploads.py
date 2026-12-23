import io

import pytest
from PIL import Image

from app.errors import AppError
from app.services import uploads
from tests.conftest import make_jpeg, make_settings, register
from fastapi.testclient import TestClient
from app.main import create_app


def test_exif_is_stripped_and_image_reencoded():
    raw = make_jpeg(exif=True)
    assert len(Image.open(io.BytesIO(raw)).getexif()) > 0  # sanity: input has metadata
    out = uploads.process_image(raw)
    img = Image.open(io.BytesIO(out.data))
    assert img.format == "JPEG" and len(img.getexif()) == 0


def test_large_images_are_downscaled():
    out = uploads.process_image(make_jpeg(size=(4000, 3000)))
    assert max(out.width, out.height) == uploads.MAX_SIDE


def test_png_with_alpha_is_flattened_to_jpeg():
    buf = io.BytesIO()
    Image.new("RGBA", (200, 100), (255, 0, 0, 80)).save(buf, format="PNG")
    out = uploads.process_image(buf.getvalue())
    assert Image.open(io.BytesIO(out.data)).mode == "RGB"


@pytest.mark.parametrize("payload", [b"", b"just some text pretending to be a photo",
                                     b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
                                     b"GIF89a\x01\x00\x01\x00\x00\x00\x00;", b"\xff\xd8\xff\xe0 truncated"])
def test_non_images_are_rejected(payload):
    with pytest.raises(AppError) as exc:
        uploads.process_image(payload)
    assert exc.value.status_code == 400 and exc.value.code == "invalid_image"


def test_gif_is_not_an_allowed_format():
    buf = io.BytesIO()
    Image.new("P", (10, 10)).save(buf, format="GIF")
    with pytest.raises(AppError):
        uploads.process_image(buf.getvalue())


def test_stored_files_use_random_names_and_stay_inside_upload_dir(tmp_path):
    a = uploads.store_image(tmp_path, "drafts", b"x")
    b = uploads.store_image(tmp_path, "drafts", b"x")
    assert a != b and a.startswith("drafts/") and a.endswith(".jpg")
    assert uploads.resolve_path(tmp_path, a) is not None
    assert uploads.resolve_path(tmp_path, "../../etc/passwd") is None
    assert uploads.resolve_path(tmp_path, "drafts/../../x") is None


def test_oversized_upload_rejected_while_streaming(tmp_path):
    app = create_app(make_settings(tmp_path, max_upload_mb=1))
    with TestClient(app) as c:
        h = register(c)
        big = b"\xff\xd8\xff" + b"0" * (2 * 1024 * 1024)
        r = c.post("/api/reports/drafts", data={"lat": "19", "lng": "72", "note": "x"},
                   files={"image": ("big.jpg", big, "image/jpeg")}, headers=h)
        assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"


def test_upload_endpoint_rejects_fake_image(client):
    h = register(client)
    r = client.post("/api/reports/drafts", data={"lat": "19", "lng": "72", "note": "x"},
                    files={"image": ("evil.jpg", b"<?php echo 1; ?>", "image/jpeg")}, headers=h)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_image"
