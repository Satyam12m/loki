import os
from dataclasses import dataclass
from functools import cached_property
from typing import Protocol

import httpx


@dataclass
class Generation:
    text: str
    prompt_tokens: int | None
    completion_tokens: int | None


class LLMProvider(Protocol):
    def ready(self) -> bool: ...
    def generate(self, messages: list[dict], schema: dict | None, *, max_tokens: int | None = None) -> Generation: ...


class Ollama:
    def __init__(self):
        self.url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        self.model = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:1.5b")

    def ready(self):
        response = httpx.get(f"{self.url}/api/tags", timeout=4)
        response.raise_for_status()
        names = {item["name"] for item in response.json()["models"]}
        return self.model in names or f"{self.model}:latest" in names

    @cached_property
    def capabilities(self):
        response = httpx.post(f"{self.url}/api/show", json={"model": self.model}, timeout=10)
        response.raise_for_status()
        return response.json()

    def generate(self, messages, schema, *, max_tokens=None):
        payload = dict(model=self.model, messages=messages, stream=False, keep_alive="30m",
                       options={"num_ctx": 8192, "num_predict": max_tokens or (320 if schema else 256), "temperature": 0})
        if schema:
            payload["format"] = schema
        controls = self.capabilities.get("thinking", {}).get("values", [])
        if "thinking" in self.capabilities.get("capabilities", []):
            if schema and "medium" in controls:
                payload["think"] = "medium"
            elif not schema and "low" in controls:
                payload["think"] = "low"
            else:
                payload["think"] = bool(schema)
        response = httpx.post(f"{self.url}/api/chat", json=payload, timeout=180)
        response.raise_for_status()
        data = response.json()
        return Generation(data["message"]["content"], data.get("prompt_eval_count"), data.get("eval_count"))


class Gemini:
    def __init__(self):
        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
        self.headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"]}

    def ready(self):
        response = httpx.get(self.url, headers=self.headers, timeout=8)
        response.raise_for_status()
        return "generateContent" in response.json().get("supportedGenerationMethods", [])

    def generate(self, messages, schema, *, max_tokens=None):
        contents = [
            {"role": "model" if m["role"] == "assistant" else "user",
             "parts": [{"text": m["content"]}]}
            for m in messages[1:]
        ]
        config = {"temperature": 0}
        if max_tokens:
            config["maxOutputTokens"] = max_tokens
        if schema:
            config.update(responseMimeType="application/json", responseJsonSchema=schema)
        payload = {"systemInstruction": {"parts": [{"text": messages[0]["content"]}]},
                   "contents": contents, "generationConfig": config}
        response = httpx.post(f"{self.url}:generateContent", headers=self.headers,
                              json=payload, timeout=90)
        response.raise_for_status()
        data = response.json()
        for candidate in data.get("candidates", []):
            if candidate.get("finishReason") != "STOP":
                continue
            parts = candidate.get("content", {}).get("parts", [])
            text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
            if text.strip():
                usage = data.get("usageMetadata", {})
                return Generation(text, usage.get("promptTokenCount"), usage.get("candidatesTokenCount"))
        raise ValueError("Gemini returned no answer text")
