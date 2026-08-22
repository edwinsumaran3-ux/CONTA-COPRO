"""CONTA-COPRO AI — Agentes autónomos con arquitectura de bucle (loop).

Dos motores complementarios:

1. engine.py           — Motor determinista por pasos (sin LLM, siempre disponible).
2. reasoning_agent.py  — Agente IA REAL: razonamiento ReAct con LLM
                         (Gemini/Claude/Ollama) + memoria persistente + SQL seguro.
3. transcription.py    — Voz a texto (Gemini audio / OpenAI Whisper).
"""
from src.application.services.ai_agents.engine import (  # noqa: F401
    AGENTS_REGISTRY,
    AgentReport,
    AuditorAgent,
    CfoAgent,
    ContableSeniorAgent,
    MasterAgent,
    ReadOnlySqlTool,
    SqlAutonomoAgent,
    list_agents,
    run_agent,
)
from src.application.services.ai_agents.reasoning_agent import (  # noqa: F401
    run_reasoning_agent,
)
from src.application.services.ai_agents.transcription import (  # noqa: F401
    transcribe_audio,
)