"""Offline keyword-rule provider for development and tests.

Everything it returns is labelled `mock_ai` and its reasoning text says so. It does NOT look at photos.
"""
from __future__ import annotations

import re
import zlib
from typing import Any

import numpy as np

from ..config import Settings
from ..enums import Category, Hazard, Provenance
from .base import AIProvider, AnalysisResult, BriefResult, EmbeddingResult
from .schemas import VisionAnalysis

MOCK_MODEL = "mock-keyword-rules-v1"

CATEGORY_KEYWORDS: dict[Category, tuple[str, ...]] = {
    Category.POTHOLE: ("pothole", "crater", "road damage", "broken road", "caved", "गड्ढा", "गड्ढे", "खड्डा", "खड्डे", "खड्ड्य", "सड़क टूट", "रस्ता खराब"),
    Category.GARBAGE: ("garbage", "trash", "waste", "dump", "litter", "rubbish", "कचरा", "कूड़ा", "कचरे", "कचऱ्या", "घाण"),
    Category.STREETLIGHT: ("streetlight", "street light", "lamp", "bulb", "dark", "बत्ती", "लाइट", "दिवा", "दिवे", "पथदिवे", "अंधेरा", "अंधार"),
    Category.WATERLOGGING: ("waterlog", "water log", "flood", "stagnant", "पानी भर", "जलभराव", "जल भराव", "पाणी साचल", "साचल", "पाणी तुंबल"),
    Category.WATER_LEAK: ("leak", "burst", "pipeline", "pipe", "गळती", "रिसाव", "लीक", "पाइप", "पाईप", "नळ"),
    Category.SEWAGE: ("sewage", "sewer", "manhole", "gutter", "drain", "सीवर", "गटार", "नाला", "मैनहोल", "ड्रेनेज", "नाली"),
    Category.DAMAGED_INFRA: ("footpath", "pavement", "railing", "divider", "signboard", "bench", "फुटपाथ", "पदपथ", "रेलिंग"),
}
HIGH_RISK = ("accident", "danger", "deep", "open manhole", "live wire", "collapse", "injur", "child", "school",
             "hospital", "खतर", "धोक", "अपघात", "दुर्घटना", "गंभीर", "बच्च", "मुल")
LOW_RISK = ("minor", "small", "slight", "छोटा", "छोटी", "थोडा", "किंचित")

_TOKEN = re.compile(r"[\w\u0900-\u097F]+", re.UNICODE)


def detect_language(text: str) -> str:
    if not text.strip():
        return "none"
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "other"
    dev = sum(1 for c in letters if "\u0900" <= c <= "\u097F")
    if dev / len(letters) > 0.4:
        marathi_markers = ("आहे", "नाही", "झाले", "आणि", "येथे", "साचल", "खड्ड")
        return "mr" if any(m in text for m in marathi_markers) else "hi"
    return "en"


class MockProvider(AIProvider):
    mode = "mock"

    def __init__(self, settings: Settings):
        self.settings = settings

    def describe(self) -> dict[str, Any]:
        return {
            "mode": "mock", "provider": "mock", "model": MOCK_MODEL, "live_ready": False,
            "notice": "Mock mode: keyword rules, not a real AI. Photos are not inspected.",
        }

    def analyze_report(self, *, image_bytes, note, output_language, location_hint="") -> AnalysisResult:
        text = (note or "").lower()
        scores = {c: sum(text.count(k.lower()) for k in kws) for c, kws in CATEGORY_KEYWORDS.items()}
        best, hits = max(scores.items(), key=lambda kv: kv[1])
        has_image, has_note = image_bytes is not None, bool(text.strip())

        if not has_image and not has_note:
            data = VisionAnalysis(is_civic_issue=False, rejection_reason="MOCK: no photo and no note were provided.",
                                  evidence="note_only")
        else:
            category = best if hits else Category.OTHER
            risk_hits = sum(text.count(k) for k in HIGH_RISK)
            severity = 5 if risk_hits >= 2 else 4 if risk_hits == 1 else 2 if any(k in text for k in LOW_RISK) else 3
            matched = [k for k in CATEGORY_KEYWORDS.get(category, ()) if k.lower() in text][:3]
            cat_reason = (f"MOCK keyword rule matched {', '.join(matched)} in the note — not an AI assessment."
                          if matched else "MOCK: no category keyword found in the note — not an AI assessment.")
            sev_reason = (f"MOCK: {risk_hits} high-risk keyword(s) found." if risk_hits
                          else "MOCK: default moderate severity; photos are not inspected in mock mode.")
            hazards = [Hazard.HEALTH] if category in (Category.GARBAGE, Category.SEWAGE) else \
                      [Hazard.TRAFFIC] if category == Category.POTHOLE else \
                      [Hazard.ELECTRICAL] if category == Category.STREETLIGHT and risk_hits else []
            label = category.value.replace("_", " ")
            summary = re.sub(r"\s+", " ", note or "").strip()[:300]
            data = VisionAnalysis(
                is_civic_issue=True,
                evidence="image_and_note" if has_image and has_note else "image_only" if has_image else "note_only",
                visual_description_en="",  # mock never looks at photos; the UI shows the mock warning instead
                note_summary_en=summary,
                detected_language=detect_language(note or ""),
                category=category,
                category_confidence=0.55 if hits else 0.2,
                category_reasoning_en=cat_reason,
                category_reasoning_local="" if output_language == "en" else cat_reason,
                severity=severity,
                severity_reasoning_en=sev_reason,
                severity_reasoning_local="" if output_language == "en" else sev_reason,
                hazards=hazards,
                complaint_subject_en=f"Complaint regarding {label}",
                complaint_body_en=(
                    f"Respectfully, I wish to report a {label} issue"
                    f"{' near ' + location_hint if location_hint else ''}. {summary} "
                    "I request the concerned department to inspect and resolve this at the earliest. "
                    "(Template text generated in mock mode.)"),
            )
        return AnalysisResult(Provenance.MOCK_AI, MOCK_MODEL, data, latency_ms=1)

    def embed_text(self, text: str) -> EmbeddingResult:
        dims = self.settings.embedding_dimensions
        vec = np.zeros(dims, dtype=np.float32)
        tokens = _TOKEN.findall((text or "").lower())
        for tok in tokens:
            for feat in (tok, *[tok[i:i + 3] for i in range(max(0, len(tok) - 2))]):
                h = zlib.crc32(feat.encode("utf-8"))
                vec[h % dims] += 1.0 if (h >> 16) & 1 else -1.0
        norm = float(np.linalg.norm(vec))
        if norm:
            vec /= norm
        return EmbeddingResult(Provenance.MOCK_AI, f"{MOCK_MODEL}-{dims}d", vec.tolist())

    def generate_brief(self, stats: dict[str, Any], language: str) -> BriefResult:
        t = stats.get("totals", {})
        spots = stats.get("hotspots", [])[:3]
        top_cat = (stats.get("by_category") or [{}])[0]
        lines = [
            f"**Template summary (mock mode — not AI-generated).** {t.get('open', 0)} reports are open and "
            f"{t.get('resolved', 0)} resolved out of {t.get('total', 0)} in the system.",
            "",
            "**What stands out**",
            f"- {stats.get('critical_open', 0)} open report(s) are at critical priority.",
            f"- {stats.get('sla', {}).get('breached_open', 0)} open report(s) are past their SLA deadline.",
        ]
        if top_cat.get("category"):
            lines.append(f"- Most frequent category in the period: {top_cat['category'].replace('_', ' ')} ({top_cat.get('count', 0)}).")
        if spots:
            lines += ["", "**Needs attention**"]
            lines += [f"- {s['label']}: {s['count']} open report(s), mostly {s['dominant_category'].replace('_', ' ')}." for s in spots]
        return BriefResult("template", "template-v1", "\n".join(lines))
