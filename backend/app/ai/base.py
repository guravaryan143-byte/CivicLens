"""AI provider interface. Live (Gemini) and mock providers implement the same contract."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from .schemas import VisionAnalysis


class AIConfigError(RuntimeError):
    """AI is misconfigured (e.g. live mode without an API key)."""


class AIProviderError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


@dataclass(frozen=True)
class AnalysisResult:
    provenance: str          # live_ai | mock_ai
    model_name: str
    data: VisionAnalysis
    latency_ms: int


@dataclass(frozen=True)
class EmbeddingResult:
    provenance: str
    model_name: str
    vector: list[float]      # L2-normalised


@dataclass(frozen=True)
class BriefResult:
    provenance: str          # live_ai | template
    model_name: str
    content: str


class AIProvider(ABC):
    mode: str                # "live" | "mock"

    @abstractmethod
    def describe(self) -> dict[str, Any]:
        """Public, secret-free description used by /api/meta."""

    @abstractmethod
    def analyze_report(self, *, image_bytes: bytes | None, note: str, output_language: str,
                       location_hint: str = "") -> AnalysisResult:
        """Vision + NLP assessment of one citizen submission."""

    @abstractmethod
    def embed_text(self, text: str) -> EmbeddingResult:
        """Semantic embedding used for duplicate detection."""

    @abstractmethod
    def generate_brief(self, stats: dict[str, Any], language: str) -> BriefResult:
        """Narrative summary of the aggregate statistics for officers."""
