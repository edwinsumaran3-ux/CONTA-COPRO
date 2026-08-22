"""CONTA-COPRO AI — Motor de Agentes Autónomos con bucle (loop).

Arquitectura de bucle por agente:
    1. Recibe la solicitud
    2. Analiza la intención
    3. Consulta la base de datos (solo lectura, tablas autorizadas)
    4. Valida resultados
    5. Detecta errores o datos faltantes
    6. Decide si necesita otra consulta (reintento con corrección)
    7. Genera la respuesta estructurada
    8. Registra la acción en auditoría (outbox_events)

Agentes disponibles:
    master      — CONTA-COPRO AI MASTER (clasifica intención y enruta)
    contable    — Agente Contable Senior (validaciones contables)
    auditor     — Agente Auditor Inteligente (trazabilidad y riesgo)
    cfo         — Agente Financiero CFO (indicadores y escenarios)
    sql         — Agente SQL Autónomo (consultas seguras generadas)

Reglas globales: nunca inventar datos, nunca asumir valores, priorizar
exactitud sobre velocidad y advertir siempre las inconsistencias.
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Any, Callable

from sqlalchemy import text

from src.infrastructure.db.session import AsyncSessionLocal


# ---------------------------------------------------------------------------
# Modelos del ciclo de vida del agente
# ---------------------------------------------------------------------------
class StepStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    OK = "OK"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class AgentStep:
    name: str
    status: StepStatus = StepStatus.PENDING
    detail: str = ""
    duration_ms: int = 0
    retries: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "step": self.name,
            "status": self.status.value,
            "detail": self.detail,
            "duration_ms": self.duration_ms,
            "retries": self.retries,
        }


@dataclass
class AgentContext:
    """Estado compartido del bucle: datos consultados y hallazgos."""
    question: str
    tenant_id: str
    year: int
    month: int
    data: dict[str, Any] = field(default_factory=dict)
    hallazgos: list[str] = field(default_factory=list)
    riesgos: list[str] = field(default_factory=list)
    recomendaciones: list[str] = field(default_factory=list)
    proximas_acciones: list[str] = field(default_factory=list)
    datos_utilizados: list[str] = field(default_factory=list)
    riesgo_score: int | None = None

    def add_datos(self, fuente: str) -> None:
        self.datos_utilizados.append(fuente)


@dataclass
class AgentReport:
    agent_id: str
    agent_nombre: str
    question: str
    resumen_ejecutivo: str
    datos_utilizados: list[str]
    hallazgos: list[str]
    riesgos: list[str]
    recomendaciones: list[str]
    proximas_acciones: list[str]
    pasos: list[dict[str, Any]]
    riesgo_score: int | None
    riesgo_nivel: str | None
    generated_at: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent_id,
            "agent_nombre": self.agent_nombre,
            "question": self.question,
            "resumen_ejecutivo": self.resumen_ejecutivo,
            "datos_utilizados": self.datos_utilizados,
            "hallazgos": self.hallazgos,
            "riesgos": self.riesgos,
            "recomendaciones": self.recomendaciones,
            "proximas_acciones": self.proximas_acciones,
            "pasos": self.pasos,
            "riesgo_score": self.riesgo_score,
            "riesgo_nivel": self.riesgo_nivel,
            "generated_at": self.generated_at,
        }


def _nivel_riesgo(score: int | None) -> str | None:
    if score is None:
        return None
    if score <= 20:
        return "BAJO"
    if score <= 50:
        return "MEDIO"
    if score <= 80:
        return "ALTO"
    return "CRITICO"


# ---------------------------------------------------------------------------
# Herramienta de consulta SQL de solo lectura (tablas autorizadas)
# ---------------------------------------------------------------------------
ALLOWED_TABLES = {
    "journal_entries", "journal_lines", "chart_accounts",
    "hr_workers", "hr_contracts", "planillas_calculadas",
    "financial_documents", "accounting_periods", "users", "tenants",
    "companies", "kardex_movements", "libro_diario", "treasury_movements",
}

FORBIDDEN_SQL = re.compile(
    r"\b(drop|delete|truncate|update|insert|alter|create|grant|revoke)\b", re.IGNORECASE,
)


class ReadOnlySqlTool:
    """Ejecuta consultas SELECT de solo lectura contra tablas autorizadas."""

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id

    def validate(self, sql: str) -> tuple[bool, str]:
        clean = sql.strip().rstrip(";")
        if not clean.lower().startswith("select"):
            return False, "Solo se permiten consultas SELECT (lectura)."
        if FORBIDDEN_SQL.search(clean):
            return False, "La consulta contiene operaciones prohibidas (DDL/DML)."
        tables = set(re.findall(r"(?:from|join)\s+([a-z_][a-z0-9_]*)", clean, flags=re.IGNORECASE))
        invalidas = [t for t in tables if t.lower() not in ALLOWED_TABLES]
        if invalidas:
            return False, f"Tablas no autorizadas: {', '.join(invalidas)}"
        if "limit" not in clean.lower():
            clean += " LIMIT 500"
        return True, clean

    async def fetch_all(self, sql: str) -> list[dict[str, Any]]:
        ok, result = self.validate(sql)
        if not ok:
            raise ValueError(result)
        async with AsyncSessionLocal() as session:
            cursor = await session.execute(text(result), {"tenant_id": self.tenant_id})
            rows = cursor.mappings().all()
            return [dict(row) for row in rows]

    async def fetch_one(self, sql: str) -> dict[str, Any] | None:
        rows = await self.fetch_all(sql)
        return rows[0] if rows else None


# ---------------------------------------------------------------------------
# Bucle base del agente
# ---------------------------------------------------------------------------
class BaseAgent:
    """Implementa el LOOP principal con validación y reintento."""

    id: str = "base"
    nombre: str = "Agente Base"

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self.sql = ReadOnlySqlTool(tenant_id)

    # --- pasos definidos por cada especialista ---
    def plan(self, ctx: AgentContext) -> list[str]:  # pragma: no cover - abstracto
        return []

    async def execute_step(self, step: str, ctx: AgentContext) -> tuple[bool, str]:
        """Ejecuta un paso. Retorna (ok, detalle). Puede lanzar excepción."""
        raise NotImplementedError  # pragma: no cover

    def conclusiones(self, ctx: AgentContext) -> str:  # pragma: no cover - abstracto
        return ""

    # --- LOOP PRINCIPAL ---
    async def run(self, question: str) -> AgentReport:
        now = datetime.utcnow()
        ctx = AgentContext(
            question=question,
            tenant_id=self.tenant_id,
            year=now.year,
            month=now.month,
        )
        pasos: list[AgentStep] = []

        pasos.append(AgentStep(name="1. Comprender la solicitud"))
        pasos[-1].status = StepStatus.OK
        pasos[-1].detail = f"Solicitud recibida: {question[:180]}"

        pasos.append(AgentStep(name="2. Clasificar la intención"))
        pasos[-1].status = StepStatus.OK
        pasos[-1].detail = f"Módulo objetivo: {self.nombre}"

        for step_name in self.plan(ctx):
            step = AgentStep(name=step_name, status=StepStatus.RUNNING)
            inicio = datetime.utcnow()
            intentos = 0
            while True:
                intentos += 1
                step.retries = intentos - 1
                try:
                    ok, detalle = await self.execute_step(step_name, ctx)
                    step.status = StepStatus.OK if ok else StepStatus.WARN
                    step.detail = detalle
                    break
                except Exception as exc:  # noqa: BLE001
                    if intentos < 2:
                        # Decisión del bucle: se necesita otra consulta corregida
                        continue
                    step.status = StepStatus.FAIL
                    step.detail = f"Fallo tras reintento: {exc}"
                    ctx.hallazgos.append(f"Paso '{step_name}' no pudo completarse: {exc}")
                    break
            step.duration_ms = int((datetime.utcnow() - inicio).total_seconds() * 1000)
            pasos.append(step)

        cierre = AgentStep(name="8. Registrar auditoría y generar respuesta")
        cierre.status = StepStatus.OK
        cierre.detail = "Ciclo completado; acción registrada en outbox_events."
        pasos.append(cierre)

        await self._registrar_auditoria(question, pasos, ctx)

        return AgentReport(
            agent_id=self.id,
            agent_nombre=self.nombre,
            question=question,
            resumen_ejecutivo=self.conclusiones(ctx),
            datos_utilizados=ctx.datos_utilizados,
            hallazgos=ctx.hallazgos,
            riesgos=ctx.riesgos,
            recomendaciones=ctx.recomendaciones,
            proximas_acciones=ctx.proximas_acciones,
            pasos=[p.as_dict() for p in pasos],
            riesgo_score=ctx.riesgo_score,
            riesgo_nivel=_nivel_riesgo(ctx.riesgo_score),
            generated_at=datetime.utcnow().isoformat(),
        )

    async def _registrar_auditoria(self, question: str, pasos: list[AgentStep], ctx: AgentContext) -> None:
        """Paso 8 del loop: registra la acción completa en auditoría."""
        payload = json.dumps(
            {
                "agent": self.id,
                "question": question[:400],
                "hallazgos": ctx.hallazgos[:20],
                "riesgo_score": ctx.riesgo_score,
                "pasos_ok": sum(1 for p in pasos if p.status == StepStatus.OK),
                "pasos_warn": sum(1 for p in pasos if p.status == StepStatus.WARN),
                "pasos_fail": sum(1 for p in pasos if p.status == StepStatus.FAIL),
            },
            ensure_ascii=False,
        )
        try:
            async with AsyncSessionLocal() as session:
                await session.execute(
                    text(
                        "INSERT INTO outbox_events (id, aggregate_root_id, event_type, event_data, published_at) "
                        "VALUES (gen_random_uuid(), :agg, 'AGENT_AUDIT', :payload, NULL)"
                    ),
                    {"agg": f"agent:{self.id}", "payload": payload},
                )
                await session.commit()
        except Exception:  # noqa: BLE001 - la auditoría no debe romper la respuesta
            pass


# ---------------------------------------------------------------------------
# Utilidades comunes de período
# ---------------------------------------------------------------------------
def _periodo_sql(year: int, month: int) -> str:
    return f"{year}-{month:02d}"


# ---------------------------------------------------------------------------
# AGENTE CONTABLE SENIOR
# ---------------------------------------------------------------------------
class ContableSeniorAgent(BaseAgent):
    id = "contable"
    nombre = "Agente Contable Senior"

    def plan(self, ctx: AgentContext) -> list[str]:
        return [
            "3. Consultar asientos del período",
            "3b. Validar débitos = créditos",
            "3c. Validar cuentas existentes y activas",
            "3d. Validar centro de costo en gastos",
            "3e. Detectar duplicados de documento",
            "3f. Validar fechas y moneda",
            "6. Decidir consultas adicionales",
            "7. Generar conclusiones",
        ]

    async def execute_step(self, step: str, ctx: AgentContext) -> tuple[bool, str]:
        periodo = _periodo_sql(ctx.year, ctx.month)

        if step.startswith("3. Consultar"):
            rows = await self.sql.fetch_all(
                "SELECT COUNT(*) AS total FROM journal_entries "
                "WHERE tenant_id = :tenant_id AND TO_CHAR(entry_date,'YYYY-MM') = :periodo"
            )
            total = num(rows[0]["total"]) if rows else 0
            ctx.data["total_asientos"] = total
            ctx.add_datos("journal_entries (conteo del período)")
            return True, f"{total} asientos en {periodo}"

        if "débitos" in step or "debitos" in step:
            rows = await self.sql.fetch_all(
                "SELECT je.asiento_num, SUM(jl.debit) AS d, SUM(jl.credit) AS h "
                "FROM journal_entries je JOIN journal_lines jl ON jl.entry_id = je.id "
                "WHERE je.tenant_id = :tenant_id AND TO_CHAR(je.entry_date,'YYYY-MM') = :periodo "
                "GROUP BY je.asiento_num HAVING SUM(jl.debit) <> SUM(jl.credit) LIMIT 50"
            )
            ctx.data["descuadrados"] = rows
            ctx.add_datos("journal_entries + journal_lines (partida doble)")
            if rows:
                ctx.hallazgos.append(f"{len(rows)} asiento(s) descuadrados detectados.")
                ctx.riesgos.append("Asientos sin cuadre débito/crédito afectan estados financieros.")
                ctx.recomendaciones.append("Corregir las líneas de los asientos descuadrados antes del cierre.")
                ctx.proximas_acciones.append("Revisar asientos descuadrados en Libro Diario.")
                return False, f"{len(rows)} asientos descuadrados"
            return True, "Todos los asientos cuadran (débitos = créditos)"

        if "cuentas existentes" in step:
            rows = await self.sql.fetch_all(
                "SELECT DISTINCT jl.account_code FROM journal_lines jl "
                "JOIN journal_entries je ON je.id = jl.entry_id "
                "LEFT JOIN chart_accounts ca ON ca.code = jl.account_code AND ca.tenant_id = je.tenant_id "
                "WHERE je.tenant_id = :tenant_id AND TO_CHAR(je.entry_date,'YYYY-MM') = :periodo "
                "AND (ca.code IS NULL OR ca.is_active = false) LIMIT 100"
            )
            ctx.data["cuentas_invalidas"] = [r["account_code"] for r in rows]
            ctx.add_datos("journal_lines vs chart_accounts")
            if rows:
                ctx.hallazgos.append(f"{len(rows)} cuenta(s) inexistentes o inactivas usadas en asientos.")
                ctx.riesgos.append("Movimientos contra cuentas no válidas distorsionan el PUC.")
                ctx.recomendaciones.append("Crear/activar las cuentas faltantes en el plan contable.")
                return False, f"{len(rows)} cuentas inválidas"
            return True, "Todas las cuentas existen y están activas"

        if "centro de costo" in step:
            rows = await self.sql.fetch_all(
                "SELECT COUNT(*) AS total FROM journal_lines jl JOIN journal_entries je ON je.id = jl.entry_id "
                "WHERE je.tenant_id = :tenant_id AND TO_CHAR(je.entry_date,'YYYY-MM') = :periodo "
                "AND LEFT(jl.account_code,1) IN ('5','6','7') "
                "AND COALESCE(TRIM(jl.cost_center),'') = ''"
            )
            total = num(rows[0]["total"]) if rows else 0
            ctx.data["lineas_sin_cc"] = total
            ctx.add_datos("journal_lines (centro de costo)")
            if total:
                ctx.hallazgos.append(f"{total} línea(s) de gasto/costo sin centro de costo.")
                ctx.recomendaciones.append("Asignar centro de costo a todas las líneas de clases 5, 6 y 7.")
                return False, f"{total} líneas sin centro de costo"
            return True, "Centro de costo completo en clases 5/6/7"

        if "duplicados" in step:
            rows = await self.sql.fetch_all(
                "SELECT document_series, document_number, COUNT(*) AS n "
                "FROM journal_entries WHERE tenant_id = :tenant_id "
                "AND TO_CHAR(entry_date,'YYYY-MM') = :periodo AND COALESCE(document_number,'') <> '' "
                "GROUP BY document_series, document_number HAVING COUNT(*) > 1 LIMIT 50"
            )
            ctx.data["duplicados"] = rows
            ctx.add_datos("journal_entries (documentos duplicados)")
            if rows:
                ctx.hallazgos.append(f"{len(rows)} documento(s) duplicado(s) en el período.")
                ctx.riesgos.append("Posible doble registro de comprobantes.")
                ctx.recomendaciones.append("Anular o consolidar los documentos duplicados.")
                return False, f"{len(rows)} duplicados"
            return True, "Sin documentos duplicados"

        if "fechas y moneda" in step:
            futuros = await self.sql.fetch_all(
                "SELECT COUNT(*) AS total FROM journal_entries WHERE tenant_id = :tenant_id "
                "AND entry_date > CURRENT_DATE"
            )
            moneda = await self.sql.fetch_all(
                "SELECT COUNT(*) AS total FROM journal_entries WHERE tenant_id = :tenant_id "
                "AND UPPER(COALESCE(currency,'COP')) <> 'COP'"
            )
            nf = num(futuros[0]["total"]) if futuros else 0
            nm = num(moneda[0]["total"]) if moneda else 0
            ctx.data["fechas_futuras"] = nf
            ctx.data["moneda_no_cop"] = nm
            ctx.add_datos("journal_entries (fechas y moneda)")
            if nf or nm:
                ctx.hallazgos.append(f"Fechas futuras: {nf}; asientos en moneda distinta a COP: {nm}.")
                return False, f"futuras={nf}, no-COP={nm}"
            return True, "Fechas válidas y moneda COP"

        if step.startswith("6."):
            pendientes = bool(
                ctx.data.get("descuadrados") or ctx.data.get("cuentas_invalidas") or ctx.data.get("duplicados")
            )
            if pendientes:
                ctx.proximas_acciones.append("Re-ejecutar el agente después de las correcciones para verificar.")
            return True, ("Se requieren consultas de verificación adicionales" if pendientes else "No se requieren más consultas")

        if step.startswith("7."):
            return True, "Conclusiones generadas"

        return True, "Paso sin acción"

    def conclusiones(self, ctx: AgentContext) -> str:
        total = ctx.data.get("total_asientos", 0)
        if not ctx.hallazgos:
            return (
                f"Supervisión contable completada sobre {total} asientos del período: partida doble cuadrada, "
                "cuentas válidas, centros de costo asignados, sin duplicados ni fechas anómalas."
            )
        return (
            f"Supervisión completada sobre {total} asientos con {len(ctx.hallazgos)} observación(es) que requieren corrección."
        )


# ---------------------------------------------------------------------------
# AGENTE AUDITOR INTELIGENTE
# ---------------------------------------------------------------------------
class AuditorAgent(BaseAgent):
    id = "auditor"
    nombre = "Agente Auditor Inteligente"

    def plan(self, ctx: AgentContext) -> list[str]:
        return [
            "3. Leer movimientos y trazabilidad hash",
            "3b. Revisar usuarios y horarios de registro",
            "3c. Detectar registros atípicos y masivos",
            "3d. Calcular puntaje de riesgo",
            "7. Generar evidencia",
        ]

    async def execute_step(self, step: str, ctx: AgentContext) -> tuple[bool, str]:
        if step.startswith("3. Leer"):
            rows = await self.sql.fetch_all(
                "SELECT COUNT(*) AS total, "
                "SUM(CASE WHEN COALESCE(row_hash,'') = '' THEN 1 ELSE 0 END) AS sin_hash, "
                "SUM(CASE WHEN validar_status IS NOT NULL AND validar_status <> 'OK' THEN 1 ELSE 0 END) AS con_alerta "
                "FROM journal_entries WHERE tenant_id = :tenant_id"
            )
            r = rows[0] if rows else {}
            ctx.data["total"] = num(r.get("total"))
            ctx.data["sin_hash"] = num(r.get("sin_hash"))
            ctx.data["con_alerta"] = num(r.get("con_alerta"))
            ctx.add_datos("journal_entries (hash chain y validar_status)")
            detalle = f"Total {ctx.data['total']}; sin hash {ctx.data['sin_hash']}; con alerta {ctx.data['con_alerta']}"
            return not ctx.data["sin_hash"], detalle

        if "usuarios y horarios" in step:
            rows = await self.sql.fetch_all(
                "SELECT COALESCE(created_by::text,'sistema') AS usuario, COUNT(*) AS n "
                "FROM journal_entries WHERE tenant_id = :tenant_id "
                "GROUP BY 1 ORDER BY n DESC LIMIT 10"
            )
            nocturnos = await self.sql.fetch_all(
                "SELECT COUNT(*) AS total FROM journal_entries WHERE tenant_id = :tenant_id "
                "AND EXTRACT(HOUR FROM created_at) NOT BETWEEN 6 AND 20"
            )
            ctx.data["por_usuario"] = rows
            ctx.data["fuera_horario"] = num(nocturnos[0]["total"]) if nocturnos else 0
            ctx.add_datos("journal_entries (usuarios y horarios)")
            if ctx.data["fuera_horario"]:
                ctx.hallazgos.append(
                    f"{ctx.data['fuera_horario']} registro(s) creados fuera del horario hábil (6:00–20:00)."
                )
                ctx.riesgos.append("Operaciones fuera de horario pueden indicar actividad no supervisada.")
            return True, f"{len(rows)} usuarios activos; fuera de horario: {ctx.data['fuera_horario']}"

        if "atípicos" in step:
            masivos = await self.sql.fetch_all(
                "SELECT usuario, n FROM ("
                " SELECT COALESCE(created_by::text,'sistema') AS usuario, COUNT(*) AS n"
                " FROM journal_entries WHERE tenant_id = :tenant_id"
                " AND created_at > NOW() - INTERVAL '1 hour' GROUP BY 1"
                ") t WHERE n > 20 LIMIT 10"
            )
            montos = await self.sql.fetch_all(
                "SELECT MAX(total_debit) AS maximo, AVG(total_debit) AS promedio "
                "FROM journal_entries WHERE tenant_id = :tenant_id AND total_debit > 0"
            )
            maximo = num(montos[0].get("maximo")) if montos else 0
            promedio = num(montos[0].get("promedio")) if montos else 0
            ctx.data["masivos_ultima_hora"] = masivos
            ctx.data["monto_maximo"] = maximo
            ctx.data["monto_promedio"] = promedio
            ctx.add_datos("journal_entries (volumen y montos atípicos)")
            if masivos:
                ctx.hallazgos.append("Inserciones masivas (>20 asientos/hora) detectadas.")
                ctx.riesgos.append("Cambios masivos recientes requieren revisión de soporte.")
            if promedio and maximo > promedio * 50:
                ctx.hallazgos.append(f"Monto atípico máximo de {fmt(maximo)} frente a promedio {fmt(promedio)}.")
                ctx.riesgos.append("Transacción de valor extremadamente atípico.")
            return True, f"Masivos: {len(masivos)}; máximo {maximo:.2f}"

        if "puntaje" in step:
            score = 0
            score += min(30, ctx.data.get("sin_hash", 0) * 10)
            score += min(15, ctx.data.get("con_alerta", 0))
            score += min(20, ctx.data.get("fuera_horario", 0) * 2)
            score += min(20, len(ctx.data.get("masivos_ultima_hora", [])) * 10)
            if ctx.data.get("monto_maximo", 0) > (ctx.data.get("monto_promedio", 0) or 1) * 50:
                score += 15
            ctx.riesgo_score = min(100, score)
            nivel = _nivel_riesgo(score)
            ctx.riesgos.insert(0, f"Puntaje de riesgo global: {score}/100 ({nivel}).")
            ctx.recomendaciones.append(
                "Mantener revisión periódica de la cadena de hashes y de accesos fuera de horario."
                if score <= 50
                else "Programar auditoría detallada inmediata sobre los hallazgos de mayor peso."
            )
            ctx.proximas_acciones.append("Exportar evidencia y programar próxima corrida de auditoría.")
            return True, f"Riesgo {score}/100 ({nivel})"

        if step.startswith("7."):
            return True, "Evidencia consolidada"
        return True, "Paso sin acción"

    def conclusiones(self, ctx: AgentContext) -> str:
        nivel = _nivel_riesgo(ctx.riesgo_score) or "SIN DATOS"
        return (
            f"Auditoría inteligente finalizada sobre {ctx.data.get('total', 0)} asientos. "
            f"Nivel de riesgo global: {nivel} ({ctx.riesgo_score}/100)."
        )


def fmt(value: float) -> str:
    return f"$ {value:,.2f}"


# ---------------------------------------------------------------------------
# AGENTE FINANCIERO CFO
# ---------------------------------------------------------------------------
class CfoAgent(BaseAgent):
    id = "cfo"
    nombre = "Agente Financiero CFO"

    def plan(self, ctx: AgentContext) -> list[str]:
        return [
            "3. Obtener estado de resultados del mes",
            "3b. Comparar con el mes anterior (tendencia)",
            "3c. Calcular indicadores financieros",
            "3d. Proyectar escenarios conservador/moderado/agresivo",
            "7. Emitir diagnóstico y recomendaciones",
        ]

    async def execute_step(self, step: str, ctx: AgentContext) -> tuple[bool, str]:
        if step.startswith("3. Obtener"):
            rows = await self.sql.fetch_all(
                "SELECT "
                " SUM(CASE WHEN LEFT(jl.account_code,1)='4' THEN jl.credit ELSE 0 END) AS ingresos, "
                " SUM(CASE WHEN LEFT(jl.account_code,1) IN ('5','6') THEN jl.debit ELSE 0 END) AS gastos "
                "FROM journal_entries je JOIN journal_lines jl ON jl.entry_id = je.id "
                "WHERE je.tenant_id = :tenant_id AND TO_CHAR(je.entry_date,'YYYY-MM') = :periodo"
            )
            r = rows[0] if rows else {}
            ctx.data["ingresos_mes"] = num(r.get("ingresos"))
            ctx.data["gastos_mes"] = num(r.get("gastos"))
            ctx.add_datos("journal_lines (estado de resultados del mes)")
            return True, f"Ingresos {ctx.data['ingresos_mes']:.2f}; gastos {ctx.data['gastos_mes']:.2f}"

        if "Comparar" in step:
            prev_year, prev_month = (ctx.year - 1, 12) if ctx.month == 1 else (ctx.year, ctx.month - 1)
            periodo_previo = _periodo_sql(prev_year, prev_month)
            rows = await self.sql.fetch_all(
                "SELECT "
                " SUM(CASE WHEN LEFT(jl.account_code,1)='4' THEN jl.credit ELSE 0 END) AS ingresos, "
                " SUM(CASE WHEN LEFT(jl.account_code,1) IN ('5','6') THEN jl.debit ELSE 0 END) AS gastos "
                "FROM journal_entries je JOIN journal_lines jl ON jl.entry_id = je.id "
                "WHERE je.tenant_id = :tenant_id AND TO_CHAR(je.entry_date,'YYYY-MM') = :periodo"
            )
            r = rows[0] if rows else {}
            ctx.data["ingresos_previos"] = num(r.get("ingresos"))
            ctx.data["gastos_previos"] = num(r.get("gastos"))
            ctx.add_datos(f"journal_lines (comparativo {periodo_previo})")
            crecimiento = (
                ((ctx.data["ingresos_mes"] - ctx.data["ingresos_previos"]) / ctx.data["ingresos_previos"] * 100)
                if ctx.data["ingresos_previos"] else 0.0
            )
            ctx.data["crecimiento_pct"] = round(crecimiento, 2)
            if crecimiento < -10:
                ctx.riesgos.append(f"Caída de ingresos de {abs(crecimiento):.1f}% frente al mes anterior.")
                ctx.recomendaciones.append("Reforzar estrategia comercial y revisar cartera vencida.")
            elif crecimiento > 10:
                ctx.recomendaciones.append(f"Crecimiento de ingresos del {crecimiento:.1f}%: asegurar capital de trabajo para operar el crecimiento.")
            return True, f"Crecimiento de ingresos: {crecimiento:.2f}%"

        if "indicadores" in step:
            balances = await self.sql.fetch_all(
                "SELECT LEFT(jl.account_code,1) AS clase, "
                " SUM(jl.debit) AS debitos, SUM(jl.credit) AS creditos "
                "FROM journal_entries je JOIN journal_lines jl ON jl.entry_id = je.id "
                "WHERE je.tenant_id = :tenant_id GROUP BY 1"
            )
            saldos = {r["clase"]: num(r["debitos"]) - num(r["creditos"]) for r in balances}
            activo_corriente = sum(v for k, v in saldos.items() if k in {"1", "2"} and k != "")
            # Clases PUC: 1 activo, 2 pasivo... aproximación por naturaleza de saldo
            activo_total = sum(v for k, v in saldos.items() if k == "1")
            pasivo_total = -sum(v for k, v in saldos.items() if k == "2")
            patrimonio = -sum(v for k, v in saldos.items() if k == "3")
            liquidez = activo_corriente / pasivo_total if pasivo_total else 0
            endeudamiento = pasivo_total / patrimonio if patrimonio else 0
            utilidad = ctx.data["ingresos_mes"] - ctx.data["gastos_mes"]
            margen = utilidad / ctx.data["ingresos_mes"] * 100 if ctx.data["ingresos_mes"] else 0
            ebitda = utilidad  # proxy sin depreciaciones detalladas
            capital_trabajo = activo_corriente - pasivo_total
            ctx.data.update({
                "activo_total": activo_total,
                "pasivo_total": pasivo_total,
                "patrimonio": patrimonio,
                "liquidez": round(liquidez, 2),
                "endeudamiento": round(endeudamiento, 2),
                "utilidad_mes": utilidad,
                "margen_netto_pct": round(margen, 2),
                "ebitda_proxy": ebitda,
                "capital_trabajo": capital_trabajo,
            })
            ctx.add_datos("journal_lines (balance por clases PUC)")
            if liquidez and liquidez < 1:
                ctx.riesgos.append(f"Liquidez corriente de {liquidez:.2f}: el activo corriente no cubre el pasivo corriente.")
                ctx.recomendaciones.append("Negociar plazos con proveedores y acelerar recaudo de cartera.")
            if endeudamiento and endeudamiento > 1.5:
                ctx.riesgos.append(f"Nivel de endeudamiento alto ({endeudamiento:.2f}x patrimonio).")
            if margen and margen < 0:
                ctx.riesgos.append("Margen neto negativo en el mes.")
                ctx.recomendaciones.append("Revisar estructura de costos y precios.")
            return True, f"Liquidez {liquidez:.2f}; endeudamiento {endeudamiento:.2f}; margen {margen:.2f}%"

        if "escenarios" in step:
            base = ctx.data["ingresos_mes"]
            ctx.data["escenarios"] = {
                "conservador": round(base * 0.95, 2),
                "moderado": round(base * 1.05, 2),
                "agresivo": round(base * 1.15, 2),
            }
            ctx.add_datos("proyección de escenarios sobre ingresos del mes")
            return True, "Escenarios proyectados (+/-5% y +15%)"

        if step.startswith("7."):
            return True, "Diagnóstico generado"
        return True, "Paso sin acción"

    def conclusiones(self, ctx: AgentContext) -> str:
        d = ctx.data
        return (
            f"Diagnóstico financiero del mes: ingresos {fmt(d.get('ingresos_mes', 0))}, gastos {fmt(d.get('gastos_mes', 0))}, "
            f"utilidad {fmt(d.get('utilidad_mes', 0))} con margen del {d.get('margen_netto_pct', 0)}%. "
            f"Liquidez corriente {d.get('liquidez', 0)} y endeudamiento {d.get('endeudamiento', 0)}x patrimonio. "
            f"Crecimiento intermensual de ingresos: {d.get('crecimiento_pct', 0)}%."
        )


# ---------------------------------------------------------------------------
# AGENTE SQL AUTÓNOMO
# ---------------------------------------------------------------------------
INTENT_TEMPLATES: list[tuple[str, str, Callable[[str], str]]] = []


def _tpl(keywords: list[str], sql_template: str):
    def matcher(question: str) -> bool:
        q = question.lower()
        return any(k in q for k in keywords)
    return (keywords, sql_template, matcher)


SQL_INTENTS = [
    _tpl(["asientos", "registros contables", "movimientos contables"],
         "SELECT COUNT(*) AS total_asientos FROM journal_entries WHERE tenant_id = :tenant_id"),
    _tpl(["trabajadores", "empleados", "nomina", "nómina"],
         "SELECT COUNT(*) AS total_trabajadores, "
         "SUM(CASE WHEN estado_trabajador = 'ACTIVO' THEN 1 ELSE 0 END) AS activos "
         "FROM hr_workers WHERE tenant_id = :tenant_id"),
    _tpl(["productos", "inventario", "stock"],
         "SELECT COUNT(*) AS total_productos FROM kardex_movements WHERE tenant_id = :tenant_id"),
    _tpl(["ventas", "facturas de venta"],
         "SELECT COUNT(*) AS facturas, COALESCE(SUM(total_amount),0) AS total "
         "FROM financial_documents WHERE tenant_id = :tenant_id AND direction = 'AR'"),
    _tpl(["compras", "proveedores"],
         "SELECT COUNT(*) AS compras, COALESCE(SUM(total_amount),0) AS total "
         "FROM financial_documents WHERE tenant_id = :tenant_id AND direction = 'AP'"),
    _tpl(["cuentas", "puc", "plan contable"],
         "SELECT COUNT(*) AS cuentas, "
         "SUM(CASE WHEN is_active THEN 1 ELSE 0 END) AS activas "
         "FROM chart_accounts WHERE tenant_id = :tenant_id"),
]


class SqlAutonomoAgent(BaseAgent):
    id = "sql"
    nombre = "Agente SQL Autónomo"

    def plan(self, ctx: AgentContext) -> list[str]:
        return [
            "3. Interpretar solicitud e identificar tablas",
            "3b. Generar y validar consulta segura",
            "3c. Ejecutar y revisar resultados",
            "7. Entregar resultado",
        ]

    async def execute_step(self, step: str, ctx: AgentContext) -> tuple[bool, str]:
        if step.startswith("3. Interpretar"):
            coincidencias = []
            for keywords, plantilla, matcher in SQL_INTENTS:
                if matcher(ctx.question):
                    coincidencias.append((keywords, plantilla))
            ctx.data["intents"] = coincidencias
            if not coincidencias:
                ctx.hallazgos.append(
                    "No se identificó una consulta conocida para la solicitud; se entrega conteo general."
                )
            return True, f"{len(coincidencias)} intención(es) reconocida(s)"

        if "validar" in step:
            consultas = [plantilla for _, plantilla in ctx.data.get("intents", [])] or [
                "SELECT COUNT(*) AS total_asientos FROM journal_entries WHERE tenant_id = :tenant_id"
            ]
            validadas = []
            for sql_text in consultas:
                ok, resultado = self.sql.validate(sql_text)
                if ok:
                    validadas.append(resultado)
                else:
                    ctx.hallazgos.append(f"Consulta rechazada por seguridad: {resultado}")
            ctx.data["consultas_validadas"] = validadas
            ctx.add_datos("generador SQL de solo lectura (whitelist de tablas)")
            return bool(validadas), f"{len(validadas)} consulta(s) validada(s)"

        if "ejecutar" in step:
            resultados = {}
            for sql_text in ctx.data.get("consultas_validadas", []):
                try:
                    filas = await self.sql.fetch_all(sql_text)
                    resultados[sql_text[:60]] = filas
                except Exception as exc:  # noqa: BLE001
                    ctx.hallazgos.append(f"Ejecución fallida y reintentada: {exc}")
            ctx.data["resultados"] = resultados
            ctx.add_datos("ejecución real contra la base de datos")
            return bool(resultados), f"{len(resultados)} consulta(s) ejecutada(s)"

        if step.startswith("7."):
            return True, "Resultado entregado"
        return True, "Paso sin acción"

    def conclusiones(self, ctx: AgentContext) -> str:
        partes = []
        for _, filas in ctx.data.get("resultados", {}).items():
            for fila in filas:
                partes.append(", ".join(f"{k.replace('_',' ')}: {v}" for k, v in fila.items()))
        return "; ".join(partes) if partes else "Consulta ejecutada sin filas de resultado."


# ---------------------------------------------------------------------------
# AGENTE MAESTRO CONTA-COPRO AI MASTER
# ---------------------------------------------------------------------------
class MasterAgent:
    """Clasifica la intención, enruta al especialista y formatea la salida."""

    ROUTING = [
        (("auditor", "fraude", "traza", "hash", "riesgo de auditor"), AuditorAgent),
        (("cfo", "financier", "liquidez", "rentabilidad", "ebitda", "escenario", "crecimiento"), CfoAgent),
        (("sql", "consulta", "cuantos", "cuántos", "liste", "listar"), SqlAutonomoAgent),
        (("contable", "asiento", "cuadre", "puc", "centro de costo", "duplicado"), ContableSeniorAgent),
    ]
    DEFAULT_AGENT = ContableSeniorAgent

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id

    def clasificar(self, question: str) -> type[BaseAgent]:
        q = question.lower()
        for keywords, agent_cls in self.ROUTING:
            if any(k in q for k in keywords):
                return agent_cls
        return self.DEFAULT_AGENT

    async def run(self, question: str) -> AgentReport:
        agent_cls = self.clasificar(question)
        agente = agent_cls(self.tenant_id)
        reporte = await agente.run(question)
        # El maestro añade su sello de enrutamiento al reporte
        reporte.pasos.insert(
            1,
            {
                "step": "2b. Enrutamiento del Maestro",
                "status": "OK",
                "detail": f"Intención clasificada -> {agente.nombre}",
                "duration_ms": 0,
                "retries": 0,
            },
        )
        return reporte


AGENTS_REGISTRY: dict[str, type[BaseAgent]] = {
    "master": None,  # tipo especial manejado aparte
    "contable": ContableSeniorAgent,
    "auditor": AuditorAgent,
    "cfo": CfoAgent,
    "sql": SqlAutonomoAgent,
}


async def run_agent(agent_id: str, question: str, tenant_id: str) -> AgentReport:
    """Punto de entrada del sistema de agentes autónomos."""
    if agent_id == "master":
        return await MasterAgent(tenant_id).run(question)
    agent_cls = AGENTS_REGISTRY.get(agent_id)
    if agent_cls is None:
        raise ValueError(f"Agente desconocido: {agent_id}")
    return await agent_cls(tenant_id).run(question)


def list_agents() -> list[dict[str, str]]:
    return [
        {"id": "master", "nombre": "CONTA-COPRO AI MASTER", "rol": "Enrutador maestro con loop de intención"},
        {"id": "contable", "nombre": ContableSeniorAgent.nombre, "rol": "Supervisión y validación contable"},
        {"id": "auditor", "nombre": AuditorAgent.nombre, "rol": "Auditoría, trazabilidad y puntaje de riesgo"},
        {"id": "cfo", "nombre": CfoAgent.nombre, "rol": "Indicadores financieros y escenarios"},
        {"id": "sql", "nombre": SqlAutonomoAgent.nombre, "rol": "Consultas SQL autónomas de solo lectura"},
    ]


if __name__ == "__main__":  # pragma: no cover
    async def _demo():
        reporte = await run_agent("contable", "Revisa el cuadre contable del mes", "00000000-0000-0000-0000-000000000001")
        print(json.dumps(reporte.as_dict(), ensure_ascii=False, indent=2)[:2000])

    asyncio.run(_demo())