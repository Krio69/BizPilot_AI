import logging
import os
import re

import requests

from .provider import AIError, AIProvider, AIResult

logger = logging.getLogger(__name__)
DEFAULT_MODEL = "gemini-3.5-flash-lite"

HTTP_ERRORS = {
    400: ("bad_request", "Gemini rejected the request. Check the API key and model settings.", 502),
    401: ("auth", "Gemini authentication failed. Check the API key.", 503),
    403: ("forbidden", "Gemini access denied. Check the account and API permissions.", 503),
    404: ("model", "The configured Gemini model is unavailable. Set GEMINI_MODEL to a supported model.", 503),
    429: ("quota", "Gemini quota or rate limit exceeded. Try again later.", 503),
    500: ("server", "Gemini had an internal error. Try again.", 503),
    503: ("unavailable", "Gemini is temporarily unavailable. Try again shortly.", 503),
}


class GeminiProvider(AIProvider):
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
        # The model name becomes part of the URL, so restrict its characters.
        self.model = model if re.fullmatch(r"[A-Za-z0-9._-]+", model) else DEFAULT_MODEL

    def is_configured(self):
        return bool(self.api_key)

    def generate(self, system, messages):
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {"role": "model" if x["role"] == "assistant" else "user", "parts": [{"text": x["content"]}]}
                for x in messages
            ],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 4096},
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        try:
            response = requests.post(
                url,
                headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
                json=payload,
                timeout=45,
            )
        except requests.Timeout:
            raise AIError("timeout", "Gemini took too long to respond. Please try again.", 504)
        except requests.RequestException as exc:
            logger.warning("Gemini network error: %s", type(exc).__name__)
            raise AIError("network", "Unable to connect to Gemini. Check the internet connection.", 503)

        if response.status_code != 200:
            logger.warning("Gemini HTTP %s for model %s", response.status_code, self.model)
            code, message, status = HTTP_ERRORS.get(
                response.status_code, ("http", f"Gemini request failed (HTTP {response.status_code}).", 502)
            )
            raise AIError(code, message, status)

        try:
            data = response.json()
            if (data.get("promptFeedback") or {}).get("blockReason"):
                raise AIError("blocked", "Gemini blocked this request. Try rephrasing your question.", 422)
            candidate = (data.get("candidates") or [{}])[0]
            parts = (candidate.get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            finish = candidate.get("finishReason", "")
            usage = data.get("usageMetadata") or {}
        except (ValueError, AttributeError, TypeError, IndexError):
            raise AIError("malformed", "Gemini returned an unexpected response. Please try again.")

        if not text:
            if finish in ("SAFETY", "BLOCKLIST", "PROHIBITED_CONTENT", "RECITATION"):
                raise AIError("blocked", "Gemini did not answer because of its content filters.", 422)
            raise AIError("empty", "Gemini returned an empty response. Try asking differently.")
        return AIResult(
            text=text,
            model=self.model,
            prompt_tokens=usage.get("promptTokenCount", 0),
            output_tokens=usage.get("candidatesTokenCount", 0),
            truncated=finish == "MAX_TOKENS",
        )
