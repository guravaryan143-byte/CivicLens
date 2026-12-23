"""Step 1 of reporting: validate input, store the photo, run AI analysis, look for duplicates."""
from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from ..ai.base import AIProvider, AIProviderError
from ..config import Settings
from ..enums import LocationTag, Provenance
from ..errors import AppError
from ..models import AnalysisDraft, User, utcnow
from ..schemas import clean_text
from . import duplicates, uploads
from .reports import get_by_public_id

DRAFT_TTL = timedelta(hours=2)
_USER_FACING = {
    "invalid_api_key": "The AI service is not configured correctly. Please tell the administrator.",
    "model_unavailable": "The AI service is not configured correctly. Please tell the administrator.",
}


def parse_tags(raw: str | None) -> list[str]:
    valid = {t.value for t in LocationTag}
    tags = [t.strip() for t in (raw or "").split(",") if t.strip()]
    bad = [t for t in tags if t not in valid]
    if bad:
        raise AppError(422, "validation_error", f"Unknown location tag(s): {', '.join(bad)}.")
    return list(dict.fromkeys(tags))


def embedding_text(analysis: dict, address_text: str, note: str) -> str:
    parts = [analysis.get("visual_description_en"), analysis.get("note_summary_en"), address_text]
    text = ". ".join(p for p in parts if p)
    return text or note


def create_draft(db: Session, settings: Settings, ai: AIProvider, user: User, *, image_raw: bytes | None,
                 note: str, lat: float, lng: float, address_text: str, location_tags: list[str],
                 locale: str, run_ai: bool) -> tuple[AnalysisDraft, str]:
    note = clean_text(note) or ""
    address_text = clean_text(address_text) or ""
    if not image_raw and not note:
        raise AppError(422, "missing_input", "Add a photo or describe the problem in a few words.")
    if len(note) > 1000:
        raise AppError(422, "validation_error", "The description is too long (maximum 1000 characters).")
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise AppError(422, "validation_error", "The location is outside the valid range.")

    image_bytes = uploads.process_image(image_raw).data if image_raw else None
    draft_id = uuid.uuid4().hex
    image_path = uploads.store_image(settings.upload_dir, "drafts", image_bytes) if image_bytes else None

    analysis: dict | None = None
    provenance, model_name, latency = Provenance.NONE.value, "", 0
    vector, emb_model, found, dup_status = None, None, [], "skipped_ai_off"

    if run_ai:
        try:
            result = ai.analyze_report(image_bytes=image_bytes, note=note, output_language=locale,
                                       location_hint=address_text)
        except AIProviderError as err:
            uploads.delete_image(settings.upload_dir, image_path)
            raise AppError(503, "ai_unavailable", _USER_FACING.get(err.code, err.message),
                           {"reason": err.code, "can_continue_without_ai": True})
        analysis = result.data.model_dump(mode="json")
        provenance, model_name, latency = result.provenance, result.model_name, result.latency_ms

        if result.data.is_civic_issue:
            try:
                emb = ai.embed_text(embedding_text(analysis, address_text, note))
                vector, emb_model = emb.vector, emb.model_name
                found = duplicates.find_candidates(db, settings, lat=lat, lng=lng,
                                                   category=result.data.category.value,
                                                   vector=vector, embedding_model=emb_model)
                dup_status = "done"
            except AIProviderError:
                dup_status = "unavailable"
        else:
            dup_status = "not_applicable"

    draft = AnalysisDraft(
        id=draft_id, user_id=user.id, note=note, lat=lat, lng=lng, address_text=address_text,
        location_tags=location_tags, locale=locale, image_path=image_path, analysis=analysis,
        provenance=provenance, model_name=model_name, latency_ms=latency,
        embedding=duplicates.to_bytes(vector) if vector else None, embedding_model=emb_model,
        duplicates=found, expires_at=utcnow() + DRAFT_TTL)
    db.add(draft)
    db.commit()
    return draft, dup_status


def draft_duplicates_view(db: Session, draft: AnalysisDraft) -> list[dict]:
    """Attach a lightweight public summary to each stored candidate (skipping reports that vanished)."""
    from .serializers import report_summary

    out = []
    for cand in draft.duplicates or []:
        try:
            rep = get_by_public_id(db, cand["public_id"])
        except AppError:
            continue
        out.append({"public_id": cand["public_id"], "similarity": cand["similarity"],
                    "distance_m": cand["distance_m"], "verdict": cand["verdict"],
                    "report": report_summary(rep, viewer=None)})
    return out
