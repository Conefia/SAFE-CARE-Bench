"""One OpenAI Chat Completions call with the same request fields as arm S's model call (model,
temperature, max_completion_tokens) and no system prompt. Standard library only."""

from __future__ import annotations

from typing import Any

from .common import error_code, post_json, with_retries

URL = "https://api.openai.com/v1/chat/completions"
TIMEOUT_S = 120


class OpenAIChat:
    def __init__(self, key: str, url: str = URL, sleep: Any = None) -> None:
        self.key, self.url, self.sleep = key, url, sleep

    def complete(self, model: str, messages: list[dict[str, str]], max_tokens: int,
                 temperature: float = 0) -> dict[str, Any]:
        """A result dict: text, returned_model, system_fingerprint, finish_reason, token counts,
        retries, error (None on success). Never raises on an HTTP failure."""
        body = {"model": model, "messages": messages, "temperature": temperature,
                "max_completion_tokens": max_tokens}
        status, resp, retries = with_retries(
            lambda: post_json(self.url, body, {"Authorization": f"Bearer {self.key}"}, TIMEOUT_S),
            sleep=self.sleep)
        if status != 200:
            return {"text": "", "returned_model": "", "system_fingerprint": None, "finish_reason": None,
                    "tokens_in": 0, "tokens_out": 0, "reasoning_tokens": None, "retries": retries,
                    "error": error_code(status, resp)}
        choice = (resp.get("choices") or [{}])[0]
        usage = resp.get("usage") or {}
        return {
            "text": (choice.get("message") or {}).get("content") or "",
            "returned_model": resp.get("model") or "",
            "system_fingerprint": resp.get("system_fingerprint"),
            "finish_reason": choice.get("finish_reason"),
            "tokens_in": int(usage.get("prompt_tokens") or 0),
            "tokens_out": int(usage.get("completion_tokens") or 0),
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "retries": retries,
            "error": None,
        }
