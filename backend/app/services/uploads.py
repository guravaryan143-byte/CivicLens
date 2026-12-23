"""Secure image handling: bounded read, real decode, EXIF/GPS strip, re-encode, random names."""
from __future__ import annotations

import io
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from ..errors import AppError

Image.MAX_IMAGE_PIXELS = 40_000_000  # decompression-bomb guard (Pillow raises above 2x this)
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_SIDE = 1600
MAX_INPUT_PIXELS = 40_000_000


@dataclass(frozen=True)
class ProcessedImage:
    data: bytes
    width: int
    height: int


async def read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks so an oversized file is rejected without loading it all."""
    chunks, total = [], 0
    while chunk := await upload.read(64 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise AppError(413, "file_too_large",
                           f"The photo is larger than {max_bytes // (1024 * 1024)} MB. Please choose a smaller one.")
        chunks.append(chunk)
    return b"".join(chunks)


def process_image(raw: bytes) -> ProcessedImage:
    if not raw:
        raise AppError(400, "invalid_image", "The uploaded file is empty.")
    try:
        probe = Image.open(io.BytesIO(raw))
        fmt = (probe.format or "").upper()
        if fmt not in ALLOWED_FORMATS:
            raise AppError(400, "invalid_image", "Only JPEG, PNG or WebP photos are accepted.")
        if probe.width * probe.height > MAX_INPUT_PIXELS:
            raise AppError(400, "invalid_image", "The photo resolution is too large.")
        probe.verify()  # structural check; the handle is unusable afterwards
        img = Image.open(io.BytesIO(raw))
        img.load()
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError, ValueError):
        raise AppError(400, "invalid_image", "That file is not a readable photo.")

    img = ImageOps.exif_transpose(img)  # honour camera rotation BEFORE metadata is dropped
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        canvas = Image.new("RGB", img.size, (255, 255, 255))
        canvas.paste(img, mask=img.getchannel("A"))
        img = canvas
    else:
        img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85, optimize=True)  # fresh encode: no EXIF, no GPS, no ICC
    return ProcessedImage(out.getvalue(), img.width, img.height)


def store_image(upload_dir: Path, folder: str, data: bytes) -> str:
    """Write bytes under upload_dir/folder with a random name; returns the relative path."""
    rel = Path(folder) / f"{uuid.uuid4().hex}.jpg"
    target = (upload_dir / rel).resolve()
    if upload_dir.resolve() not in target.parents:
        raise AppError(400, "invalid_path", "Invalid storage path.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return rel.as_posix()


def resolve_path(upload_dir: Path, rel: str) -> Path | None:
    target = (upload_dir / rel).resolve()
    if upload_dir.resolve() not in target.parents or not target.is_file():
        return None
    return target


def move_image(upload_dir: Path, rel: str, new_folder: str) -> str:
    src = resolve_path(upload_dir, rel)
    if src is None:
        raise AppError(404, "not_found", "Image not found.")
    new_rel = Path(new_folder) / src.name
    dest = upload_dir / new_rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    src.replace(dest)
    return new_rel.as_posix()


def delete_image(upload_dir: Path, rel: str | None) -> None:
    if not rel:
        return
    path = resolve_path(upload_dir, rel)
    if path:
        path.unlink(missing_ok=True)
