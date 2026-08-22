"""CONTA-COPRO AI — Memoria conversacional persistente del agente.

Guarda el historial de cada sesión (tenant + session_id) en la tabla
``agent_conversations`` para que el agente RAZONE con contexto: recuerda
preguntas anteriores, cifras ya consultadas y decisiones tomadas.

La tabla se crea automáticamente al primer uso (patrón _apply_schema_patches),
sin requerir migraciones Alembic.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import text

from src.config import settings
from src.infrastructure.db.session import AsyncSessionLocal

_TABLE_READY = False

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS agent_conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    session_id VARCHAR(80) NOT NULL,
    role VARCHAR(16) NOT NULL,
    content TEXT NOT NULL,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""

_CREATE_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_agent_conversations_session
ON agent_conversations (tenant_id, session_id, created_at)
"""


async def ensure_memory_table() -> None:
    """Crea la tabla de memoria si aún no existe (idempotente)."""
    global _TABLE_READY  # noqa: PLW0603
    if _TABLE_READY:
        return
    async with AsyncSessionLocal() as session:
        await session.execute(text(_CREATE_TABLE_SQL))
        await session.execute(text(_CREATE_INDEX_SQL))
        await session.commit()
    _TABLE_READY = True


def full_session_key(tenant_id: str, session_id: str) -> str:
    """Clave compuesta tenant:sessión acotada a 80 caracteres."""
    raw = f"{tenant_id}:{session_id}".strip()
    return raw[:80]


async def save_message(
    *,
    tenant_id: str,
    session_id: str,
    role: str,
    content: str,
    meta: dict[str, Any] | None = None,
) -> None:
    """Persiste un mensaje (role: 'user' | 'assistant' | 'system')."""
    await ensure_memory_table()
    payload = json.dumps(meta or {}, ensure_ascii=False, default=str)
    async with AsyncSessionLocal() as session:
        await session.execute(
            text(
                "INSERT INTO agent_conversations (tenant_id, session_id, role, content, meta) "
                "VALUES (:tenant_id, :session_id, :role, :content, CAST(:meta AS JSONB))"
            ),
            {
                "tenant_id": tenant_id,
                "session_id": full_session_key(tenant_id, session_id),
                "role": role[:16],
                "content": content,
                "meta": payload,
            },
        )
        await session.commit()


async def get_history(tenant_id: str, session_id: str, limit: int | None = None) -> list[dict[str, Any]]:
    """Historial cronológico de la sesión (más antiguo primero).

    Retorna [{"role", "content", "created_at"}]; limita a los últimos N mensajes.
    """
    await ensure_memory_table()
    max_messages = limit or settings.agent_memory_max_messages
    async with AsyncSessionLocal() as session:
        cursor = await session.execute(
            text(
                "SELECT role, content, created_at FROM ("
                " SELECT role, content, created_at"
                " FROM agent_conversations"
                " WHERE tenant_id = :tenant_id AND session_id = :session_id"
                " ORDER BY created_at DESC LIMIT :limit"
                ") t ORDER BY t.created_at ASC"
            ),
            {
                "tenant_id": tenant_id,
                "session_id": full_session_key(tenant_id, session_id),
                "limit": int(max_messages),
            },
        )
        rows = cursor.mappings().all()
    return [
        {
            "role": str(row["role"]),
            "content": str(row["content"]),
            "created_at": row["created_at"].isoformat() if isinstance(row["created_at"], datetime) else str(row["created_at"]),
        }
        for row in rows
    ]


async def clear_session(tenant_id: str, session_id: str) -> int:
    """Borra la memoria de una sesión. Retorna cuántos mensajes eliminó."""
    await ensure_memory_table()
    async with AsyncSessionLocal() as session:
        cursor = await session.execute(
            text("DELETE FROM agent_conversations WHERE tenant_id = :tenant_id AND session_id = :session_id"),
            {
                "tenant_id": tenant_id,
                "session_id": full_session_key(tenant_id, session_id),
            },
        )
        await session.commit()
        return int(cursor.rowcount or 0)


async def list_sessions(tenant_id: str, limit: int = 20) -> list[dict[str, Any]]:
    """Sesiones recientes del tenant con conteo de mensajes."""
    await ensure_memory_table()
    async with AsyncSessionLocal() as session:
        cursor = await session.execute(
            text(
                "SELECT session_id, COUNT(*) AS messages, MAX(created_at) AS last_at "
                "FROM agent_conversations WHERE tenant_id = :tenant_id "
                "GROUP BY session_id ORDER BY last_at DESC LIMIT :limit"
            ),
            {"tenant_id": tenant_id, "limit": int(limit)},
        )
        rows = cursor.mappings().all()
    return [
        {
            "session_id": str(r["session_id"]),
            "messages": int(r["messages"] or 0),
            "last_at": r["last_at"].isoformat() if isinstance(r["last_at"], datetime) else str(r["last_at"]),
        }
        for r in rows
    ]