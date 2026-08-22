"""CONTA-COPRO AI — Proveedores LLM para el razonamiento del agente.

Cadena de proveedores configurable (settings.agent_llm_provider):

    auto    -> gemini -> claude -> ollama -> None (fallback determinista)
    gemini  -> Google Generative Language API (generateContent)
    claude  -> Anthropic Messages API
    ollama  -> servidor local Ollama (/api/chat)

Todos exponen ``chat(messages) -> str`` donde ``messages`` es una lista de
diccionarios {"role": "system"|"user"|"assistant", "content": str}.

Si ningún proveedor está configurado, ``get_llm_provider()`` retorna None y
el agente de razonamiento degrada al motor determinista existente
(MasterAgent por palabras clave), de modo que el sistema nunca queda inoperante.
"""
from __future__ import annotations

import httpx

from src.config import settings


class LLMError(RuntimeError):
    """Error genérico de un proveedor LLM."""


class BaseLLMProvider:
    name = "base"
    model = ""

    async def chat(self, messages: list[dict[str, str]], *, temperature: float = 0.2) -> str:
        raise NotImplementedError  # pragma: no cover

    @staticmethod
    def _split_system(messages: list[dict[str, str]]) -> tuple[str, list[dict[str, str]]]:
        system_parts = [m["content"] for m in messages if m.get("role") == "system"]
        rest = [m for m in messages if m.get("role") != "system"]
        return "\n\n".join(system_parts), rest


class GeminiProvider(BaseLLMProvider):
    """Google Gemini vía Generative Language API (misma clave del OCR fiscal)."""

    name = "gemini"

    def __init__(self, api_key: str | None, model: str):
        self.api_key = api_key
        self.model = model or "gemini-2.0-flash"

    async def chat(self, messages: list[dict[str, str]], *, temperature: float = 0.2) -> str:
        if not self.api_key:
            raise LLMError("GEMINI_API_KEY no configurada")
        system_text, rest = self._split_system(messages)
        contents = [
            {
                "role": "model" if m.get("role") == "assistant" else "user",
                "parts": [{"text": m.get("content", "")}],
            }
            for m in rest
        ]
        payload: dict = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
            },
        }
        if system_text:
            payload["systemInstruction"] = {"parts": [{"text": system_text}]}

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(url, params={"key": self.api_key}, json=payload)
            if not response.is_success:
                raise LLMError(f"Gemini error {response.status_code}: {response.text[:300]}")
            data = response.json()
        parts = (
            data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        )
        text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
        if not text:
            raise LLMError("Gemini devolvió una respuesta vacía")
        return text


class ClaudeProvider(BaseLLMProvider):
    """Anthropic Claude vía Messages API."""

    name = "claude"

    def __init__(self, api_key: str | None, model: str):
        self.api_key = api_key
        self.model = model or "claude-haiku-4-5-20251001"

    async def chat(self, messages: list[dict[str, str]], *, temperature: float = 0.2) -> str:
        if not self.api_key:
            raise LLMError("CLAUDE_API_KEY no configurada")
        system_text, rest = self._split_system(messages)
        payload = {
            "model": self.model,
            "max_tokens": 2048,
            "temperature": temperature,
            "messages": [
                {
                    "role": m.get("role") if m.get("role") in ("user", "assistant") else "user",
                    "content": m.get("content", ""),
                }
                for m in rest
            ],
        }
        if system_text:
            payload["system"] = system_text
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages", headers=headers, json=payload,
            )
            if not response.is_success:
                raise LLMError(f"Claude error {response.status_code}: {response.text[:300]}")
            data = response.json()
        blocks = data.get("content", [])
        text = "".join(str(b.get("text", "")) for b in blocks if isinstance(b, dict)).strip()
        if not text:
            raise LLMError("Claude devolvió una respuesta vacía")
        return text


class OllamaProvider(BaseLLMProvider):
    """Ollama local (privado, sin costo, sin datos fuera de la empresa)."""

    name = "ollama"

    def __init__(self, base_url: str, model: str):
        self.base_url = (base_url or "http://localhost:11434").rstrip("/")
        self.model = model or "llama3.1"

    async def chat(self, messages: list[dict[str, str]], *, temperature: float = 0.2) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": m.get("role", "user"), "content": m.get("content", "")}
                for m in messages
            ],
            "stream": False,
            "options": {"temperature": temperature},
        }
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"Ollama inaccesible en {self.base_url}: {exc}") from exc
        if not response.is_success:
            raise LLMError(f"Ollama error {response.status_code}: {response.text[:300]}")
        data = response.json()
        text = str((data.get("message") or {}).get("content", "")).strip()
        if not text:
            raise LLMError("Ollama devolvió una respuesta vacía")
        return text


def _provider_chain() -> list[BaseLLMProvider]:
    """Construye la cadena de proveedores según settings.agent_llm_provider."""
    preference = (settings.agent_llm_provider or "auto").lower().strip()
    candidates: dict[str, BaseLLMProvider] = {}
    if settings.gemini_api_key:
        candidates["gemini"] = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    if settings.claude_api_key:
        candidates["claude"] = ClaudeProvider(settings.claude_api_key, settings.claude_model)
    # Ollama siempre candidato: si el servidor no responde se descarta en runtime.
    candidates["ollama"] = OllamaProvider(settings.ollama_base_url, settings.ollama_model)

    if preference in candidates:
        return [candidates[preference]]
    ordered = ["gemini", "claude", "ollama"]
    return [candidates[k] for k in ordered if k in candidates]


async def get_llm_provider() -> BaseLLMProvider | None:
    """Retorna el primer proveedor disponible; None si no hay ninguno.

    Para 'auto' prueba cada proveedor con un ping mínimo antes de entregarlo.
    """
    chain = _provider_chain()
    preference = (settings.agent_llm_provider or "auto").lower().strip()
    for provider in chain:
        if provider.name == "ollama" and preference != "ollama":
            # En modo auto, Ollama solo cuenta si el servidor local responde.
            try:
                async with httpx.AsyncClient(timeout=3) as client:
                    probe = await client.get(f"{provider.base_url}/api/tags")
                if not probe.is_success:
                    continue
            except httpx.HTTPError:
                continue
        return provider
    return None


def describe_providers() -> list[dict[str, str]]:
    """Catálogo de proveedores configurados (para diagnóstico /agents/status)."""
    configured: list[dict[str, str]] = []
    if settings.gemini_api_key:
        configured.append({"provider": "gemini", "model": settings.gemini_model, "status": "ok"})
    if settings.claude_api_key:
        configured.append({"provider": "claude", "model": settings.claude_model, "status": "ok"})
    configured.append({"provider": "ollama", "model": settings.ollama_model, "base_url": settings.ollama_base_url})
    return configured