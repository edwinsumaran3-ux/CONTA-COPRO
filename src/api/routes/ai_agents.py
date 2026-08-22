"""Rutas API de los Agentes Autónomos CONTA-COPRO (arquitectura de loop).

Motor determinista (loop por pasos):
    POST /agents/master        — Agente Maestro: clasifica intención y enruta
    POST /agents/{agent_id}/run — Ejecuta un agente específico
    GET  /agents               — Lista de agentes disponibles

Agente IA REAL (razonamiento ReAct con LLM + memoria + voz):
    POST   /agents/chat                     — Conversación con razonamiento
    GET    /agents/chat/{session_id}/history — Historial de la sesión
    DELETE /agents/chat/{session_id}         — Borrar memoria de la sesión
    POST   /agents/transcribe                — Voz a texto (Gemini/Whisper)
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from src.api.dependencies import get_current_context
from src.application.services.ai_agents import list_agents, run_agent
from src.application.services.ai_agents.memory import clear_session, get_history
from src.application.services.ai_agents.reasoning_agent import run_reasoning_agent
from src.application.services.ai_agents.transcription import transcribe_audio

router = APIRouter(prefix="/agents", tags=["Agentes Autónomos IA"])


class AgentRunPayload(BaseModel):
    question: str = Field(min_length=3, max_length=1000, description="Solicitud en lenguaje natural")


class AgentChatPayload(BaseModel):
    question: str = Field(min_length=2, max_length=2000, description="Pregunta en lenguaje natural")
    session_id: str = Field(default="default", min_length=1, max_length=64, description="Identificador de sesión para la memoria")


@router.get("")
async def agents_catalog(ctx=Depends(get_current_context)):
    """Catálogo de agentes autónomos disponibles."""
    return {"tenant_id": ctx["tenant_id"], "agents": list_agents()}


@router.post("/master")
async def run_master_agent(payload: AgentRunPayload, ctx=Depends(get_current_context)):
    """CONTA-COPRO AI MASTER: clasifica la intención, enruta al especialista
    y ejecuta el bucle completo hasta entregar una respuesta confiable."""
    try:
        reporte = await run_agent("master", payload.question, ctx["tenant_id"])
        return reporte.as_dict()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error en el agente maestro: {exc}") from exc


@router.post("/{agent_id}/run")
async def run_specific_agent(agent_id: str, payload: AgentRunPayload, ctx=Depends(get_current_context)):
    """Ejecuta un agente especializado con el bucle completo:
    comprender -> clasificar -> consultar -> validar -> detectar errores ->
    decidir otra consulta -> generar respuesta -> registrar auditoría."""
    try:
        reporte = await run_agent(agent_id, payload.question, ctx["tenant_id"])
        return reporte.as_dict()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error ejecutando el agente: {exc}") from exc


# ---------------------------------------------------------------------------
# AGENTE IA REAL: razonamiento ReAct con LLM, memoria y voz
# ---------------------------------------------------------------------------
@router.post("/chat")
async def agent_chat(payload: AgentChatPayload, ctx=Depends(get_current_context)):
    """Conversa con CONTA-COPRO AI: contador público colombiano senior y abogado
    tributarista que RAZONA en bucle ReAct (pensamiento -> herramienta SQL ->
    observación -> ... -> respuesta), con memoria persistente de la sesión."""
    try:
        result = await run_reasoning_agent(
            question=payload.question,
            tenant_id=ctx["tenant_id"],
            session_id=payload.session_id,
        )
        return dict(result)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error en el agente de razonamiento: {exc}") from exc


@router.get("/chat/{session_id}/history")
async def agent_chat_history(session_id: str, ctx=Depends(get_current_context)):
    """Historial de la sesión conversacional (memoria del agente)."""
    try:
        history = await get_history(ctx["tenant_id"], session_id)
        return {"tenant_id": ctx["tenant_id"], "session_id": session_id, "messages": history}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error leyendo la memoria: {exc}") from exc


@router.delete("/chat/{session_id}")
async def agent_chat_clear(session_id: str, ctx=Depends(get_current_context)):
    """Borra la memoria conversacional de la sesión."""
    try:
        deleted = await clear_session(ctx["tenant_id"], session_id)
        return {"tenant_id": ctx["tenant_id"], "session_id": session_id, "deleted": deleted}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error borrando la memoria: {exc}") from exc


@router.post("/transcribe")
async def agent_transcribe(file: UploadFile = File(...), ctx=Depends(get_current_context)):
    """Voz a texto: transcribe audio grabado (Gemini audio o Whisper)."""
    try:
        file_bytes = await file.read()
        mime_type = file.content_type or "audio/webm"
        result = await transcribe_audio(file_bytes, mime_type, file.filename)
        return result
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error transcribiendo el audio: {exc}") from exc
