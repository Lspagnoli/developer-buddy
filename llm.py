from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_FALLBACK_MODEL = "gemini-3.1-flash-lite"
REQUEST_TIMEOUT_MS = 30_000
TRANSIENT_KINDS = ("unavailable", "timeout")
RETRY_DELAY_SECONDS = 1.5

logger = logging.getLogger("shellgrammite.llm")


class LLMError(Exception):
    MESSAGES = {
        "no_key": "No model key is configured on the server, so the buddy cannot run live.",
        "auth": "The model service rejected the server's API key.",
        "quota": "Today's free model quota is used up (it resets at midnight Pacific time).",
        "unavailable": "The model service is temporarily unavailable.",
        "timeout": "The model service took too long to answer.",
        "bad_request": "The model service rejected the request.",
        "bad_response": "The model returned an empty or unreadable response.",
    }

    def __init__(self, kind: str, detail: str = ""):
        self.kind = kind
        self.detail = detail
        super().__init__(f"{kind}: {detail}")

    @property
    def user_message(self) -> str:
        return self.MESSAGES.get(self.kind, "The model call failed.")


@dataclass
class LLMConfig:
    api_key: str | None
    model: str = DEFAULT_MODEL
    fallback_model: str | None = DEFAULT_FALLBACK_MODEL


def load_config(secrets=None) -> LLMConfig:
    def get(name):
        try:
            if secrets is not None and name in secrets:
                return secrets[name]
        except Exception:
            pass
        return os.environ.get(name)

    return LLMConfig(
        api_key=get("GEMINI_API_KEY"),
        model=get("GEMINI_MODEL") or DEFAULT_MODEL,
        fallback_model=get("GEMINI_FALLBACK_MODEL") or DEFAULT_FALLBACK_MODEL,
    )


def _classify(exc: Exception) -> LLMError:
    from google.genai import errors

    text = str(exc)
    if isinstance(exc, errors.APIError):
        code = getattr(exc, "code", None)
        if code == 429:
            return LLMError("quota", text)
        if code in (401, 403):
            return LLMError("auth", text)
        if code == 400 and "API key" in text:
            return LLMError("auth", text)
        if code is not None and code >= 500:
            return LLMError("unavailable", text)
        return LLMError("bad_request", text)
    if "timed out" in text.lower() or "timeout" in type(exc).__name__.lower():
        return LLMError("timeout", f"{type(exc).__name__}: {text}")
    return LLMError("unavailable", f"{type(exc).__name__}: {text}")


class GeminiLLM:
    def __init__(self, config: LLMConfig):
        if not config.api_key:
            raise LLMError("no_key", "GEMINI_API_KEY is not set")
        from google import genai
        from google.genai import types

        self._types = types
        self.config = config
        self._client = genai.Client(
            api_key=config.api_key,
            http_options=types.HttpOptions(
                timeout=REQUEST_TIMEOUT_MS,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def complete(self, system: str, messages: list[dict]) -> tuple[str, str]:
        models = [self.config.model]
        if self.config.fallback_model and self.config.fallback_model != self.config.model:
            models.append(self.config.fallback_model)

        last_error: LLMError | None = None
        for model in models:
            for attempt in (1, 2):
                try:
                    return self._call(model, system, messages), model
                except LLMError as err:
                    last_error = err
                except Exception as exc:
                    last_error = _classify(exc)
                logger.warning("Model call failed: model=%s attempt=%d kind=%s detail=%s",
                               model, attempt, last_error.kind, last_error.detail[:500])
                if last_error.kind in TRANSIENT_KINDS and attempt == 1:
                    time.sleep(RETRY_DELAY_SECONDS)
                    continue
                break
            if last_error.kind not in ("quota",) + TRANSIENT_KINDS:
                break
        raise last_error

    def _call(self, model: str, system: str, messages: list[dict]) -> str:
        types = self._types
        contents = [
            types.Content(role=m["role"], parts=[types.Part(text=m["text"])]) for m in messages
        ]
        response = self._client.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                temperature=0.2,
                max_output_tokens=1500,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            raise LLMError("bad_response", "empty response")
        return text