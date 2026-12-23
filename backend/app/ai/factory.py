"""Chooses the provider. Live mode never silently degrades to mock."""
from __future__ import annotations

from ..config import Settings
from .base import AIConfigError, AIProvider
from .mock_provider import MockProvider


def build_provider(settings: Settings) -> AIProvider:
    if settings.ai_mode == "mock":
        return MockProvider(settings)
    if not settings.gemini_api_key.get_secret_value().strip():
        raise AIConfigError(
            "AI_MODE=live but GEMINI_API_KEY is empty. Add your key to backend/.env "
            "(free key: https://aistudio.google.com/apikey) or set AI_MODE=mock for offline development."
        )
    from .gemini_provider import GeminiProvider  # imported lazily so mock mode needs no network libs

    return GeminiProvider(settings)
