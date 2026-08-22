"""
Endpoints del catálogo maestro de artículos.
Multi-empresa · Multi-rubro · PUC Colombia (Decreto 2650/1993).
Fuente única de datos: src/config/catalog.json (vía src.domain.item_catalog).
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from src.api.dependencies import get_current_context
from src.domain.item_catalog import CATALOG as _ITEM_CATALOG

router = APIRouter(prefix="/catalog", tags=["Catalog"])

# =========================================================================
# DATOS DEL CATÁLOGO MAESTRO — fuente única: src/config/catalog.json
# Sincronizado con el frontend vía itemCatalog.ts para garantizar coherencia.
# =========================================================================

RUBROS: dict[str, str] = {
    "GE": "General (Todas las empresas)",
    "MI": "Minería",
    "CO": "Construcción",
    "FA": "Fabricación / Manufactura",
    "CM": "Comercial / Ventas",
    "DI": "Distribución / Logística",
    "AG": "Agropecuario",
    "PE": "Pesca / Acuicultura",
    "SA": "Salud / Farmacéutico",
    "HO": "Hostelería / Restaurantes",
    "TR": "Transporte",
    "EN": "Energía / Utilities",
    "TE": "Tecnología / TI",
    "RE": "Inmobiliaria / Real Estate",
    "ED": "Educación",
}

# Cuentas PUC Colombia (Decreto 2650/1993) — clase 14 inventarios y clase 15 PP&E
PUC_INVENTARIO: dict[str, str] = {
    "1405": "Materias Primas",
    "1410": "Productos en Proceso",
    "1430": "Productos Terminados",
    "1435": "Mercancías no Fabricadas por la Empresa",
    "1504": "Terrenos",
    "1508": "Construcciones y Edificaciones",
    "1516": "Maquinaria y Equipo",
    "1520": "Equipo de Oficina",
    "1524": "Equipo de Computación y Comunicación",
    "1528": "Equipo de Transporte, Tracción y Elevación",
}

# Cuentas PUC Colombia de gasto/costo asociadas al consumo o venta del inventario
PUC_GASTO: dict[str, str] = {
    "519505": "Útiles, papelería y fotocopias",
    "519515": "Combustibles y lubricantes",
    "519595": "Otros gastos diversos",
    "514505": "Repuestos y accesorios",
    "513506": "Acueducto y alcantarillado",
    "513530": "Energía eléctrica",
    "513540": "Teléfono",
    "513595": "Internet y comunicaciones",
    "516010": "Depreciación - maquinaria y equipo",
    "516015": "Depreciación - equipo de oficina y computación",
    "516025": "Depreciación - equipo de transporte",
    "516030": "Depreciación - herramientas",
    "613505": "Costo de ventas - mercancías",
    "710501": "Costo de producción - materias primas",
}

# Catálogo maestro cargado desde config/catalog.json vía item_catalog.py
# (aplica NAT_TO_GASTO / GASTO_OVERRIDES con cuentas PUC colombianas)
MASTER_CATALOG: list[dict[str, Any]] = [
    {
        "code": it["code"],
        "name": it["name"],
        "cta": it["cta"],
        "gasto": it["gasto"],
        "nat": it["nat"],
        "tk": it["tk"],
        "unit": it["unit"],
        "rubros": it["rubros"],
        "ai_keywords": it["ai_keywords"],
        "aliases": it.get("aliases") or [],
    }
    for it in _ITEM_CATALOG
]


# Enriquecer el catálogo con nombres de cuentas
def _enrich(item: dict) -> dict:
    item["cta_name"]   = PUC_INVENTARIO.get(item["cta"], item["cta"])
    item["gasto_name"] = PUC_GASTO.get(item["gasto"], item["gasto"])
    return item


MASTER_CATALOG = [_enrich(i) for i in MASTER_CATALOG]


# =========================================================================
# FUNCIÓN DE MATCHING IA
# =========================================================================

def match_catalog_item(description: str, account_code: str | None = None, rubro: str | None = None) -> dict | None:
    """
    Dado el texto de una línea de factura y opcionalmente la cuenta PUC asignada por la IA,
    retorna el artículo del catálogo más probable.
    """
    desc = description.lower()
    # cta_prefix: primeros 4 dígitos PUC para buscar en catálogo (el catálogo indexa a 4 dígitos)
    # account_code completo se preserva para el asiento contable
    cta_prefix = (account_code or "")[:4]

    pool = MASTER_CATALOG
    if rubro:
        pool = [i for i in MASTER_CATALOG if rubro in i["rubros"] or "GE" in i["rubros"]]

    best: dict | None = None
    best_score = 0

    for item in pool:
        # Si hay cuenta PUC, solo considerar ítems de esa cuenta
        if cta_prefix and item["cta"] != cta_prefix:
            continue

        score = 0
        for kw in (item.get("ai_keywords") or []):
            if kw in desc:
                score += 2
        for alias in (item.get("aliases") or []):
            if alias.lower() in desc:
                score += 3
        if item["name"].lower() in desc:
            score += 5

        if score > best_score:
            best_score = score
            best = item

    return best if best_score >= 2 else None


# =========================================================================
# PAYLOADS
# =========================================================================

class RubroSetupPayload(BaseModel):
    tenant_id: str
    rubros: list[str]   # ["MI","GE"] — rubro principal + secundarios


class AiMatchPayload(BaseModel):
    description: str
    account_code: str | None = None
    rubro: str | None = None


class AiMatchBatchPayload(BaseModel):
    items: list[dict]   # Lista de items de factura {"description":..., "account_code":...}
    rubro: str | None = None


# =========================================================================
# ENDPOINTS
# =========================================================================

@router.get("/rubros")
async def list_rubros():
    """Retorna todos los rubros disponibles con su metadata."""
    return [{"code": k, "name": v} for k, v in RUBROS.items()]


@router.get("/items")
async def list_catalog_items(
    rubro: str | None = None,
    cta: str | None = None,
    nat: str | None = None,
    tk: str | None = None,
    search: str | None = None,
    limit: int = 500,
):
    """
    Lista artículos del catálogo con filtros opcionales.
    - rubro: filtrar por industria (GE, MI, CO, FA, CM, DI, AG, PE, SA, HO, TR, EN, TE, RE, ED)
    - cta: filtrar por cuenta PUC de inventario (1435, 1405, 1524...)
    - nat: filtrar por naturaleza (SU, MP, ME, HE...)
    - tk: filtrar por token (P, T, F)
    - search: búsqueda por nombre/alias
    """
    pool = MASTER_CATALOG

    if rubro:
        pool = [i for i in pool if rubro in i["rubros"] or "GE" in i["rubros"]]
    if cta:
        pool = [i for i in pool if i["cta"] == cta]
    if nat:
        pool = [i for i in pool if i["nat"] == nat]
    if tk:
        pool = [i for i in pool if i["tk"] == tk]
    if search:
        q = search.lower()
        pool = [i for i in pool if q in i["name"].lower()
                or any(q in a.lower() for a in (i.get("aliases") or []))
                or any(q in k.lower() for k in (i.get("ai_keywords") or []))]

    return pool[:limit]


@router.get("/items/{code}")
async def get_catalog_item(code: str):
    """Retorna un artículo específico del catálogo por código."""
    item = next((i for i in MASTER_CATALOG if i["code"] == code), None)
    if not item:
        raise HTTPException(status_code=404, detail=f"Artículo {code} no encontrado en catálogo")
    return item


@router.get("/puc/inventario")
async def get_puc_inventario():
    """Retorna todas las cuentas PUC de inventario."""
    return [{"code": k, "name": v} for k, v in PUC_INVENTARIO.items()]


@router.get("/puc/gasto")
async def get_puc_gasto():
    """Retorna todas las cuentas PUC de gasto."""
    return [{"code": k, "name": v} for k, v in PUC_GASTO.items()]


@router.post("/ai/match")
async def ai_match_single(payload: AiMatchPayload):
    """
    Dado el texto de una línea de factura, retorna el artículo del catálogo más probable.
    Usado por la IA al leer facturas de compra.
    """
    match = match_catalog_item(payload.description, payload.account_code, payload.rubro)
    if not match:
        return {"matched": False, "item": None, "confidence": 0}
    # Calcular confianza simple
    desc = payload.description.lower()
    hits = sum(1 for kw in (match.get("ai_keywords") or []) if kw in desc)
    confidence = min(0.99, 0.5 + (hits * 0.1))
    return {"matched": True, "item": match, "confidence": round(confidence, 2)}


@router.post("/ai/match-batch")
async def ai_match_batch(payload: AiMatchBatchPayload):
    """
    Procesa en lote todos los ítems de una factura y asigna código de catálogo a cada uno.
    Retorna la lista enriquecida para el checklist de validación.
    """
    results = []
    for item in payload.items:
        desc = item.get("description", "")
        acc  = item.get("account_code", "")
        match = match_catalog_item(desc, acc, payload.rubro)

        desc_l = desc.lower()
        confidence = 0.0
        if match:
            hits = sum(1 for kw in (match.get("ai_keywords") or []) if kw in desc_l)
            confidence = min(0.99, 0.5 + (hits * 0.1))

        results.append({
            **item,
            "catalog_code":    match["code"]     if match else None,
            "catalog_name":    match["name"]     if match else None,
            # cta = primeros 4 dígitos PUC (grupo para el token de almacén)
            # account_code completo se preserva en el campo "account_code" original del item
            "cta":             match["cta"]      if match else (acc[:4] if acc else "1435"),
            "cta_name":        match["cta_name"] if match else PUC_INVENTARIO.get(acc[:4] if acc else "1435", "Mercancías no Fabricadas"),
            "gasto":           match["gasto"]    if match else "519595",
            "gasto_name":      match["gasto_name"] if match else "Otros gastos diversos",
            "nat":             match["nat"]      if match else "SU",
            "tk":              match["tk"]       if match else "F",
            "unit":            match["unit"]     if match else item.get("unit", "UND"),
            "catalog_matched": match is not None,
            "ai_confidence":   confidence,
        })
    return results


@router.post("/tenant/setup-rubros")
async def setup_tenant_rubros(payload: RubroSetupPayload, ctx=Depends(get_current_context)):
    """
    Configura el rubro principal de la empresa.
    Retorna el subconjunto del catálogo aplicable.
    """
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")

    # Filtrar catálogo para los rubros seleccionados
    catalog = [i for i in MASTER_CATALOG
               if any(r in i["rubros"] or "GE" in i["rubros"] for r in payload.rubros)]

    return {
        "tenant_id": payload.tenant_id,
        "rubros": payload.rubros,
        "catalog_count": len(catalog),
        "catalog": catalog,
    }