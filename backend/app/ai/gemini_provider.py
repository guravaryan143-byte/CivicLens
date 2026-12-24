"""Live provider backed by the Gemini API (google-genai SDK)."""
from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any, Callable

import httpx
import numpy as np
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from ..config import Settings
from ..enums import Provenance
from .base import AIProvider, AIProviderError, AnalysisResult, BriefResult, EmbeddingResult
from .prompts import (ANALYSIS_SYSTEM_PROMPT, BRIEF_SYSTEM_PROMPT, build_analysis_prompt,
                      build_brief_prompt)
from .schemas import AIOutputError, GeminiVisionSchema, parse_vision_json

log = logging.getLogger("civiclens.ai")
_FLASH = re.compile(r"^gemini-(\d+(?:\.\d+)*)-flash$")  # excludes -lite, -preview, -image, -tts, -live …
_RETRYABLE = {"rate_limited", "upstream_error", "timeout", "network_error"}


class GeminiProvider(AIProvider):
    mode = "live"

    def __init__(self, settings: Settings, client: Any | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.settings = settings
        self._sleep = sleep
        self._lock = threading.Lock()
        self._model: str | None = None if settings.gemini_model.strip().lower() == "auto" else settings.gemini_model.strip()
        if client is None:
            client = genai.Client(
                api_key=settings.gemini_api_key.get_secret_value(),
                # Keep retries in _with_retries so the total number of requests is bounded.
                http_options=types.HttpOptions(
                    timeout=settings.ai_timeout_seconds * 1000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        self._client = client

    # ───────────────────────── public description ─────────────────────────
    def describe(self) -> dict[str, Any]:
        return {
            "mode": "live", "provider": "gemini",
            "model": self._model or "auto (newest Flash model available to your key)",
            "embedding_model": self.settings.gemini_embedding_model,
            "live_ready": True,
            "notice": "Live AI: Gemini API. Free-tier content may be used by Google to improve its products.",
        }

    # ───────────────────────── model resolution ─────────────────────────
    def candidate_models(self) -> list[str]:
        if self._model:
            return [self._model]
        found: list[tuple[tuple[int, ...], str]] = []
        try:
            for m in self._client.models.list():
                name = (getattr(m, "name", "") or "").removeprefix("models/")
                actions = getattr(m, "supported_actions", None) or []
                match = _FLASH.match(name)
                if match and "generateContent" in actions:
                    found.append((tuple(int(x) for x in match.group(1).split(".")), name))
        except Exception as exc:  # noqa: BLE001
            raise self._map_error(exc) from exc
        names = [n for _, n in sorted(found, reverse=True)]
        return [*names, "gemini-flash-latest"]

    # ───────────────────────── error mapping / retries ─────────────────────────
    @staticmethod
    def _map_error(exc: Exception) -> AIProviderError:
        if isinstance(exc, AIProviderError):
            return exc
        if isinstance(exc, genai_errors.APIError):
            code = int(getattr(exc, "code", 0) or 0)
            msg = str(getattr(exc, "message", "") or exc)
            low = msg.lower()
            if code in (401, 403) or (code == 400 and "api key" in low):
                return AIProviderError("invalid_api_key",
                                       "Gemini rejected the API key. Check GEMINI_API_KEY in backend/.env.")
            if code == 404:
                return AIProviderError("model_unavailable", "That Gemini model is not available to this key.")
            if code == 429:
                if "limit: 0" in low:
                    return AIProviderError("model_unavailable", "This model has no free quota for your key.")
                return AIProviderError("rate_limited", "The AI service is busy or the quota is used up. Try again shortly.",
                                       retryable=True)
            if code == 400:
                return AIProviderError("bad_request", f"Gemini rejected the request: {msg[:200]}")
            if code == 504:
                return AIProviderError(
                    "timeout", "Gemini exceeded its server deadline. Try a supported model or shorter prompt.",
                    retryable=True,
                )
            if code >= 500:
                return AIProviderError("upstream_error", "The AI service had a temporary problem.", retryable=True)
        if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
            return AIProviderError("timeout", "The AI service took too long to answer.", retryable=True)
        if isinstance(exc, (httpx.TransportError, ConnectionError)):
            return AIProviderError("network_error", "Could not reach the AI service. Check your internet connection.",
                                   retryable=True)
        return AIProviderError("ai_error", "The AI service returned an unexpected error.")

    def _with_retries(self, fn: Callable[[], Any], attempts: int = 3) -> Any:
        last: AIProviderError | None = None
        for attempt in range(1, attempts + 1):
            try:
                return fn()
            except Exception as exc:  # noqa: BLE001
                last = self._map_error(exc)
                log.warning("Gemini call failed (attempt %s/%s): %s", attempt, attempts, last.code)
                if last.code not in _RETRYABLE or attempt == attempts:
                    raise last from exc
                # Three total attempts at most; wait 1s, then 2s (capped at 4s).
                self._sleep(min(1.0 * (2 ** (attempt - 1)), 4.0))
        raise last or AIProviderError("ai_error", "Unknown AI failure.")  # pragma: no cover

    def _generate(self, contents: list[Any], config: types.GenerateContentConfig) -> tuple[Any, str]:
        models = [self._model] if self._model else self.candidate_models()
        failure: AIProviderError | None = None
        for model in models:
            try:
                resp = self._with_retries(
                    lambda m=model: self._client.models.generate_content(model=m, contents=contents, config=config))
            except AIProviderError as err:
                if err.code == "model_unavailable":
                    failure = err
                    continue
                raise
            with self._lock:
                self._model = model  # remember the model that works
            return resp, model
        raise failure or AIProviderError("model_unavailable", "No usable Gemini model was found for this key. "
                                         "Run `python -m app.cli check-ai`.")

    # ───────────────────────── capabilities ─────────────────────────
    def analyze_report(self, *, image_bytes, note, output_language, location_hint="") -> AnalysisResult:
        started = time.perf_counter()
        contents: list[Any] = []
        if image_bytes:
            contents.append(types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"))
        contents.append(build_analysis_prompt(note=note, output_language=output_language,
                                              location_hint=location_hint, has_image=bool(image_bytes)))

        def config(with_schema: bool) -> types.GenerateContentConfig:
            return types.GenerateContentConfig(
                system_instruction=ANALYSIS_SYSTEM_PROMPT, temperature=0.2, max_output_tokens=8192,
                response_mime_type="application/json",
                response_schema=GeminiVisionSchema if with_schema else None,
            )

        try:
            resp, model = self._generate(contents, config(True))
        except AIProviderError as err:
            if err.code != "bad_request" or "schema" not in err.message.lower():
                raise
            resp, model = self._generate(contents, config(False))  # schema unsupported → prompt-only JSON

        try:
            data = parse_vision_json(getattr(resp, "text", None) or "")
        except AIOutputError as exc:
            raise AIProviderError("bad_output", "The AI answer could not be understood. Please try again.",
                                  retryable=True) from exc
        return AnalysisResult(Provenance.LIVE_AI, model, data, int((time.perf_counter() - started) * 1000))

    def embed_text(self, text: str) -> EmbeddingResult:
        dims = self.settings.embedding_dimensions
        model = self.settings.gemini_embedding_model
        resp = self._with_retries(lambda: self._client.models.embed_content(
            model=model, contents=[text or " "],
            config=types.EmbedContentConfig(task_type="SEMANTIC_SIMILARITY", output_dimensionality=dims)))
        try:
            values = np.asarray(resp.embeddings[0].values, dtype=np.float32)
        except (AttributeError, IndexError, TypeError) as exc:
            raise AIProviderError("bad_output", "The embedding service returned an unexpected answer.") from exc
        if values.size < dims:
            raise AIProviderError("bad_output", "The embedding was shorter than expected.")
        values = values[:dims]
        norm = float(np.linalg.norm(values))
        if norm == 0:
            raise AIProviderError("bad_output", "The embedding was empty.")
        return EmbeddingResult(Provenance.LIVE_AI, f"{model}-{dims}d", (values / norm).tolist())

    def generate_brief(self, stats: dict[str, Any], language: str) -> BriefResult:
        config = types.GenerateContentConfig(system_instruction=BRIEF_SYSTEM_PROMPT, temperature=0.3,
                                             max_output_tokens=4096)
        resp, model = self._generate([build_brief_prompt(stats, language)], config)
        text = (getattr(resp, "text", None) or "").strip()
        if not text:
            raise AIProviderError("bad_output", "The AI returned an empty brief. Please try again.", retryable=True)
        return BriefResult(Provenance.LIVE_AI, model, text)
