"""CONTA-COPRO AI — Voz a texto (STT) para el agente conversacional.

Cadena de transcripción:
    1. Gemini (audio inline en generateContent)  — usa GEMINI_API_KEY existente
    2. OpenAI Whisper (/v1/audio/transcriptions) — usa OPENAI_API_KEY opcional

El frontend además puede usar la Web Speech API del navegador
(reconocimiento en vivo es-CO) y solo recurrir a este endpoint cuando el
navegador no la soporta o para mayor precisión con audio grabado.
"""
from __future__ import annotations

import base64

import httpx

from src.config import settings

MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB

_GEMINI_INSTRUCTION = (
    "Transcribe EXACTAMENTE el audio adjunto a texto. El idioma es español de Colombia "
    "y el contexto es contable/financiero (términos como PUC, DIAN, nómina, IVA, utilidad). "
    "Devuelve ÚNICAMENTE la transcripción literal, sin comentarios, sin comillas y sin texto adicional."
)


async def transcribe_audio(file_bytes: bytes, mime_type: str, filename: str | None = None) -> dict:
    """Transcribe audio a texto. Retorna {status, text, provider, model}."""
    if not file_bytes:
        return {"status": "error", "text": "", "message": "Archivo de audio vacío."}
    if len(file_bytes) > MAX_AUDIO_BYTES:
        return {"status": "error", "text": "", "message": "Audio demasiado grande (máximo 15 MB)."}

    mime = (mime_type or "audio/webm").split(";")[0].strip()

    # 1) Gemini: comprensión de audio nativa multimodal
    if settings.gemini_api_key:
        try:
            text = await _transcribe_gemini(file_bytes, mime)
            if text:
                return {"status": "ok", "text": text, "provider": "gemini", "model": settings.gemini_model}
        except Exception:  # noqa: BLE001 - intentar siguiente proveedor
            pass

    # 2) OpenAI Whisper
    if settings.openai_api_key:
        try:
            text = await _transcribe_whisper(file_bytes, mime, filename)
            if text:
                return {"status": "ok", "text": text, "provider": "openai", "model": settings.whisper_model}
        except Exception:  # noqa: BLE001
            pass

    return {
        "status": "configuration_required",
        "text": "",
        "provider": None,
        "message": (
            "Transcripción no disponible: configura GEMINI_API_KEY u OPENAI_API_KEY, "
            "o usa el micrófono del navegador (Web Speech API)."
        ),
    }


async def _transcribe_gemini(file_bytes: bytes, mime_type: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": _GEMINI_INSTRUCTION},
                    {"inline_data": {"mime_type": mime_type, "data": base64.b64encode(file_bytes).decode("ascii")}},
                ],
            }
        ],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 1024},
    }
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(url, params={"key": settings.gemini_api_key}, json=payload)
        if not response.is_success:
            raise RuntimeError(f"Gemini STT error {response.status_code}: {response.text[:200]}")
        data = response.json()
    parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    return "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()


async def _transcribe_whisper(file_bytes: bytes, mime_type: str, filename: str | None) -> str:
    name = filename or "audio.webm"
    files = {"file": (name, file_bytes, mime_type)}
    data = {"model": settings.whisper_model, "language": "es", "response_format": "json"}
    headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers=headers, files=files, data=data,
        )
        if not response.is_success:
            raise RuntimeError(f"Whisper error {response.status_code}: {response.text[:200]}")
        return str(response.json().get("text", "")).strip()