"""Structured AI output: a strict internal model (with coercion) and the schema sent to Gemini."""
from __future__ import annotations

import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from ..enums import Category, Hazard

LANG_CODES = {"en", "hi", "mr", "other", "none"}
EVIDENCE = {"image_and_note", "image_only", "note_only"}


def _clip(value: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


class VisionAnalysis(BaseModel):
    """Validated, clamped AI assessment. Anything the model returns is coerced into this shape."""

    is_civic_issue: bool = True
    rejection_reason: str = ""
    evidence: str = "note_only"
    visual_description_en: str = ""
    note_summary_en: str = ""
    detected_language: str = "none"
    category: Category = Category.OTHER
    category_confidence: float = 0.5
    category_reasoning_en: str = ""
    category_reasoning_local: str = ""
    severity: int = 3
    severity_reasoning_en: str = ""
    severity_reasoning_local: str = ""
    hazards: list[Hazard] = Field(default_factory=list)
    complaint_subject_en: str = ""
    complaint_body_en: str = ""

    @field_validator("is_civic_issue", mode="before")
    @classmethod
    def _bool(cls, v):
        if isinstance(v, str):
            return v.strip().lower() in {"true", "yes", "1"}
        return bool(v) if v is not None else True

    @field_validator("category", mode="before")
    @classmethod
    def _category(cls, v):
        key = str(v or "").strip().lower().replace(" ", "_").replace("-", "_")
        return key if key in {c.value for c in Category} else Category.OTHER.value

    @field_validator("category_confidence", mode="before")
    @classmethod
    def _conf(cls, v):
        try:
            return min(1.0, max(0.0, float(v)))
        except (TypeError, ValueError):
            return 0.5

    @field_validator("severity", mode="before")
    @classmethod
    def _severity(cls, v):
        try:
            return min(5, max(1, int(round(float(v)))))
        except (TypeError, ValueError):
            return 3

    @field_validator("hazards", mode="before")
    @classmethod
    def _hazards(cls, v):
        valid = {h.value for h in Hazard}
        out: list[str] = []
        for item in v if isinstance(v, list) else []:
            key = str(item).strip().lower()
            if key in valid and key not in out:
                out.append(key)
        return out[:6]

    @field_validator("detected_language", mode="before")
    @classmethod
    def _lang(cls, v):
        key = str(v or "none").strip().lower()
        return key if key in LANG_CODES else "other"

    @field_validator("evidence", mode="before")
    @classmethod
    def _evidence(cls, v):
        key = str(v or "").strip().lower()
        return key if key in EVIDENCE else "note_only"

    @field_validator("rejection_reason", "category_reasoning_en", "category_reasoning_local",
                     "severity_reasoning_en", "severity_reasoning_local", mode="before")
    @classmethod
    def _reasons(cls, v):
        return _clip(v, 600)

    @field_validator("visual_description_en", "note_summary_en", mode="before")
    @classmethod
    def _desc(cls, v):
        return _clip(v, 500)

    @field_validator("complaint_subject_en", mode="before")
    @classmethod
    def _subject(cls, v):
        return _clip(v, 140)

    @field_validator("complaint_body_en", mode="before")
    @classmethod
    def _body(cls, v):
        return str(v or "").strip()[:1500]


class GeminiVisionSchema(BaseModel):
    """Schema handed to Gemini as `response_schema` (field order = reason first, then decide)."""

    is_civic_issue: bool
    rejection_reason: str
    evidence: Literal["image_and_note", "image_only", "note_only"]
    visual_description_en: str
    note_summary_en: str
    detected_language: Literal["en", "hi", "mr", "other", "none"]
    category_reasoning_en: str
    category: Category
    category_confidence: float
    severity_reasoning_en: str
    severity: int
    hazards: list[Hazard]
    category_reasoning_local: str
    severity_reasoning_local: str
    complaint_subject_en: str
    complaint_body_en: str


class AIOutputError(ValueError):
    """The model returned something that could not be parsed as JSON."""


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_vision_json(text: str) -> VisionAnalysis:
    cleaned = _FENCE.sub("", (text or "").strip()).strip()
    if not cleaned:
        raise AIOutputError("The AI returned an empty answer.")
    try:
        raw = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise AIOutputError("The AI answer was not valid JSON.")
        try:
            raw = json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError as exc:
            raise AIOutputError("The AI answer was not valid JSON.") from exc
    if not isinstance(raw, dict):
        raise AIOutputError("The AI answer had an unexpected shape.")
    return VisionAnalysis.model_validate(raw)
