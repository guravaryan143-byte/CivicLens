"""Duplicate detection: geo pre-filter + category match + embedding cosine similarity."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..enums import OPEN_STATUSES
from ..models import Report
from .geo import bounding_box, haversine_m


def to_bytes(vector: list[float]) -> bytes:
    return np.asarray(vector, dtype=np.float32).tobytes()


def from_bytes(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    if a.shape != b.shape:
        return 0.0
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(np.dot(a, b) / denom) if denom else 0.0


def find_candidates(db: Session, settings: Settings, *, lat: float, lng: float, category: str,
                    vector: list[float], embedding_model: str, exclude_report_ids: set[int] | None = None,
                    now: datetime | None = None) -> list[dict]:
    """Return nearby open reports that look like the same issue, best match first.

    verdict `likely_duplicate`: similarity >= DUPLICATE_SIMILARITY_THRESHOLD
    verdict `possible`:        similarity >= DUPLICATE_POSSIBLE_THRESHOLD
    Only reports embedded with the SAME model are compared (mock and live vectors never mix).
    """
    now = now or datetime.now(timezone.utc)
    min_lat, max_lat, min_lng, max_lng = bounding_box(lat, lng, settings.duplicate_radius_m)
    since = now - timedelta(days=settings.duplicate_window_days)
    rows = db.scalars(
        select(Report).where(
            Report.lat.between(min_lat, max_lat), Report.lng.between(min_lng, max_lng),
            Report.status.in_([s.value for s in OPEN_STATUSES]), Report.category == category,
            Report.created_at >= since, Report.embedding.is_not(None),
            Report.embedding_model == embedding_model)).unique().all()

    query = np.asarray(vector, dtype=np.float32)
    out = []
    for r in rows:
        if exclude_report_ids and r.id in exclude_report_ids:
            continue
        dist = haversine_m(lat, lng, r.lat, r.lng)
        if dist > settings.duplicate_radius_m:
            continue
        sim = cosine(query, from_bytes(r.embedding))
        if sim >= settings.duplicate_similarity_threshold:
            verdict = "likely_duplicate"
        elif sim >= settings.duplicate_possible_threshold:
            verdict = "possible"
        else:
            continue
        out.append({"report_id": r.id, "public_id": r.public_id, "similarity": round(sim, 3),
                    "distance_m": round(dist, 1), "verdict": verdict})
    out.sort(key=lambda c: (c["verdict"] != "likely_duplicate", -c["similarity"]))
    return out[:5]
