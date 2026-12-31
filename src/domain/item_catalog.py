"""
Catálogo maestro de artículos de almacén — thin wrapper Python.
Single source of truth: src/config/catalog.json
Derived fields (cta, nat, tk, gasto, rubros) are computed from the code.
"""
from __future__ import annotations

import json
import pathlib

_JSON = pathlib.Path(__file__).parent.parent / "config" / "catalog.json"
_raw: list[dict] = json.loads(_JSON.read_text(encoding="utf-8"))

# ──────────────────────────────────────────────────────────────────────────────
# DERIVATION MAPS
# ──────────────────────────────────────────────────────────────────────────────
NAT_TO_GASTO: dict[str, str] = {
    "SU": "519505", "CO": "519515", "EP": "519595", "LI": "519505",
    "GA": "519505", "TI": "519505", "AG": "519505", "AL": "519505",
    "HM": "519595", "FE": "519595",
    "MP": "710501", "MC": "710501", "MF": "710501", "MM": "710501", "MA": "710501",
    "ME": "613505", "MD": "613505",
    "RM": "514505", "RE": "514505", "RN": "514505", "RI": "514505",
    "MQ": "516010", "EQ": "516015", "VH": "516025", "MU": "516015",
    "HT": "516030", "HE": "516030",
    "EX": "519515", "QU": "519595", "EC": "513530", "CB": "519515",
}

GASTO_OVERRIDES: dict[str, str] = {
    "1430": "613505",
    "1405": "710501",
    
    "1516": "516010", "1528": "516025", "1524": "516015", "1560": "516030",
}

# Mapeo del código interno heredado del catálogo al PUC colombiano usado en
# compras. El código estructurado del artículo se conserva como SKU; no se usa
# directamente como cuenta contable porque sus tres primeros dígitos provienen
# del catálogo PCGE histórico.
PUC_INVENTORY_ACCOUNT: dict[str, tuple[str, str]] = {
    "1405": ("1405", "Materias primas"),
    "1410": ("1410", "Productos en proceso"),
    "1415": ("1415", "Obras de construcción en curso"),
    "1430": ("1430", "Productos terminados"),
    "1435": ("1435", "Mercancías no fabricadas por la empresa"),
    "1450": ("1450", "Repuestos y accesorios"),
    "1455": ("1455", "Materiales, repuestos y accesorios"),
    "1520": ("1520", "Maquinaria y equipo"),
    "1524": ("1524", "Equipo de oficina y herramientas"),
    "1528": ("1528", "Equipo de computación y comunicación"),
    "1544": ("1544", "Flota y equipo de transporte"),
}


def _puc_inventory_account(cta: str, nat: str, rub: str) -> tuple[str, str]:
    if cta in {"201", "202"}:
        return PUC_INVENTORY_ACCOUNT["1435"]
    if cta == "211":
        return PUC_INVENTORY_ACCOUNT["1430"]
    if cta == "231":
        return PUC_INVENTORY_ACCOUNT["1410"]
    if cta == "1405":
        # El SKU describe la naturaleza del artículo; el destino a obra se
        # resuelve con la factura/proyecto y no solo por la palabra del producto.
        return PUC_INVENTORY_ACCOUNT["1405"]
    if cta in {"241", "242"}:
        return PUC_INVENTORY_ACCOUNT["1405"]
    if cta == "1435" and nat == "HM":
        return PUC_INVENTORY_ACCOUNT["1455"]
    if cta == "1435":
        return PUC_INVENTORY_ACCOUNT["1435"]
    if cta in {"251", "252", "261", "262"}:
        return PUC_INVENTORY_ACCOUNT["1455"]
    if cta == "253":
        return PUC_INVENTORY_ACCOUNT["1450"]
    if cta == "333":
        return PUC_INVENTORY_ACCOUNT["1520"]
    if cta == "334":
        return PUC_INVENTORY_ACCOUNT["1544"]
    if cta == "335":
        return PUC_INVENTORY_ACCOUNT["1524"]
    if cta == "336":
        return PUC_INVENTORY_ACCOUNT["1528"] if nat == "EQ" else PUC_INVENTORY_ACCOUNT["1524"]
    if cta == "337":
        return PUC_INVENTORY_ACCOUNT["1524"]
    return PUC_INVENTORY_ACCOUNT["1455"]

# Kept for backward compatibility
NAT_TO_CLASS: dict[str, str] = {
    "SU": "INSUMOS", "CO": "INSUMOS", "EP": "INSUMOS", "LI": "INSUMOS",
    "GA": "INSUMOS", "TI": "INSUMOS", "AG": "INSUMOS", "AL": "INSUMOS",
    "HM": "HERRAMIENTAS", "FE": "INSUMOS",
    "MP": "MATERIA_PRIMA", "MC": "MATERIA_PRIMA", "MF": "MATERIA_PRIMA",
    "MM": "MATERIA_PRIMA", "MA": "MATERIA_PRIMA", "ME": "MERCADERIA",
    "MD": "MERCADERIA",
    "RM": "INSUMOS", "RE": "INSUMOS", "RN": "INSUMOS", "RI": "INSUMOS",
    "MQ": "ACTIVO_FIJO", "EQ": "ACTIVO_FIJO", "VH": "ACTIVO_FIJO",
    "MU": "ACTIVO_FIJO", "HT": "HERRAMIENTAS", "HE": "HERRAMIENTAS",
    "EX": "INSUMOS", "QU": "INSUMOS", "EC": "INSUMOS", "CB": "INSUMOS",
}

ALL_RUBROS = ["GE", "MI", "CO", "FA", "CM", "DI", "AG", "PE", "SA", "HO", "TR", "EN", "TE", "RE", "ED"]


def _expand(raw: dict) -> dict:
    parts = raw["c"].split("-")
    cta, nat, rub, tk = parts[0], parts[1], parts[2], parts[4]
    gasto = GASTO_OVERRIDES.get(cta) or NAT_TO_GASTO.get(nat, "519595")
    puc_account, puc_account_name = _puc_inventory_account(cta, nat, rub)
    rubros = ALL_RUBROS if raw.get("r") == "ALL" else raw.get("r", [parts[2]])
    return {
        "code": raw["c"],
        "name": raw["n"],
        "aliases": raw.get("a", []),
        "cta": cta,
        "puc_account": puc_account,
        "puc_account_name": puc_account_name,
        "nat": nat,
        "rub": parts[2],
        "tk": tk,
        "unit": raw["u"],
        "rubros": rubros,
        "gasto": gasto,
        "ai_keywords": raw["k"],
    }


CATALOG: list[dict] = [_expand(r) for r in _raw]

# Pre-compiled keyword index
_INDEX: list[tuple[list[str], dict]] = [
    (item["ai_keywords"], item) for item in CATALOG
]


def lookup(description: str, account_code: str = "") -> dict | None:
    """
    Busca en el catálogo por palabras clave de la descripción.
    Prioriza items cuya cuenta CTA coincide con account_code si se proporciona.
    Retorna el dict del catálogo o None si no hay match.
    """
    desc = description.lower()
    candidates: list[tuple[int, dict]] = []
    for keywords, item in _INDEX:
        score = 0
        for kw in keywords:
            if kw in desc:
                score += 2 if " " in kw else 1
        # Prefer an exact product/alias match over generic words such as
        # "obra", which otherwise make a safety item beat a hand tool.
        name = str(item.get("name", "")).lower()
        aliases = [str(alias).lower() for alias in item.get("aliases", [])]
        if desc and (desc in name or any(desc == alias or desc in alias for alias in aliases)):
            score += 10
        if score > 0:
            if account_code and item["cta"] and account_code.startswith(item["cta"]):
                score += 3
            candidates.append((score, item))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    best_score, best_item = candidates[0]
    return best_item if best_score >= 1 else None


def infer_nat_from_description(description: str, cta: str) -> str:
    """Infiere el código NAT a partir de la descripción para artículos nuevos."""
    desc = description.lower()
    if any(k in desc for k in ["casco", "guante", "lente", "zapato", "bota", "chaleco",
                                "arnes", "mascarilla", "careta", "extintor", "cono",
                                "overol", "uniforme"]):
        return "EP"
    if any(k in desc for k in ["gasolina", "diesel", "petroleo", "gnv", "combustible",
                                "aceite motor", "lubricante", "grasa"]):
        return "CO"
    if any(k in desc for k in ["jabon", "cloro", "lejia", "detergente",
                                "papel higienico", "desinfectante", "alcohol gel"]):
        return "LI"
    if any(k in desc for k in ["papel", "toner", "cartucho", "lapiz", "boligrafo",
                                "archivador", "folder", "cinta", "utiles"]):
        return "SU"
    if any(k in desc for k in ["pala", "pico", "lampa", "palana", "comba", "martillo",
                                "barreta", "carretilla", "serrucho", "machete", "rastrillo",
                                "zapapico", "azadon", "cincel", "espatula", "llana",
                                "plomada", "escuadra", "nivel de burbuja", "mango", "paleta"]):
        return "HM"
    if any(k in desc for k in ["laptop", "computadora", "monitor", "tablet", "celular", "cpu"]):
        return "EQ"
    if any(k in desc for k in ["ssd", "ram", "disco", "memoria", "cable utp", "cable red"]):
        return "TI"
    if any(k in desc for k in ["servidor", "switch", "router", "ups"]):
        return "EQ"
    if any(k in desc for k in ["camion", "camioneta", "auto", "vehiculo", "furgon"]):
        return "VH"
    if any(k in desc for k in ["taladro", "amoladora", "esmeril", "soldadora",
                                "compresor", "sierra", "cortadora", "rotomartillo"]):
        return "HE"
    if any(k in desc for k in ["andamio", "vibrador", "mezcladora"]):
        return "HT"
    if any(k in desc for k in ["tractor", "generador", "grupo electrogeno",
                                "maquina", "maquinaria"]):
        return "MQ"
    if any(k in desc for k in ["escritorio", "silla", "mueble", "estante", "archivero"]):
        return "MU"
    if any(k in desc for k in ["cemento", "acero", "fierro", "ladrillo", "madera", "triplay", "plancha"]):
        return "MC"
    if any(k in desc for k in ["arena", "piedra", "gravilla", "hormigon", "mineral", "concentrado"]):
        return "MM"
    if any(k in desc for k in ["filtro", "llanta", "correa", "faja", "repuesto", "pieza", "pastilla"]):
        return "RM"
    if cta.startswith("1430") or cta.startswith("1435"):
        return "ME"
    if cta.startswith("1405"):
        return "MC"
    if cta.startswith("1524"): return "EQ"
    if cta.startswith("1560"): return "HT"
    if cta.startswith("1435"):
        return "SU"
    if cta.startswith("1516"):
        return "MQ"
    if cta.startswith("1528"):
        return "VH"
    return "SU"


def infer_tk_from_description(description: str, nat: str) -> str:
    """Infiere el tipo token (P/T/F) desde naturaleza."""
    if nat in {"MQ", "EQ", "VH", "MU", "HE"}:
        return "P"
    if nat in {"HT", "RM", "RN", "RE", "RI"}:
        return "T"
    return "F"


def build_structured_code(cta: str, nat: str, rub: str = "GE", seq: int = 9999, tk: str = "F") -> str:
    """Genera un código estructurado CTA-NAT-RUB-SEQQ-TK."""
    return f"{cta}-{nat}-{rub}-{seq:04d}-{tk}"


def item_class_from_nat(nat: str) -> str:
    return NAT_TO_CLASS.get(nat, "INSUMOS")
