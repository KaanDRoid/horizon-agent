from typing import Protocol

import httpx

from horizon.config import Settings


class ChatBackend(Protocol):
    def chat(
        self, messages: list[dict], tools: list[dict] | None = None, schema: dict | None = None
    ) -> dict: ...


class OllamaBackend:
    def __init__(self, settings: Settings):
        self.settings = settings

    def chat(self, messages: list[dict], tools: list[dict] | None = None, schema: dict | None = None) -> dict:
        payload = {
            "model": self.settings.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": "5m",
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1200},
        }
        if tools:
            payload["tools"] = tools
        if schema:
            payload["format"] = schema
        response = httpx.post(
            f"{self.settings.ollama_url}/api/chat", json=payload, timeout=self.settings.timeout
        )
        response.raise_for_status()
        return response.json()["message"]
