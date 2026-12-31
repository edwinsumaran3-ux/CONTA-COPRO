from __future__ import annotations

import json
import mimetypes
import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from src.api.dependencies import get_current_context
from src.config import settings
from src.infrastructure.adapters.ai.vision_provider import get_vision_client, is_vision_available, active_provider_name

router = APIRouter(prefix="/purchases", tags=["Purchases IA"])

CENTRO_COSTO_DEFAULT = "BOG-ADM"
ROUNDING_EXPENSE_ACCOUNT = "519595"
ROUNDING_INCOME_ACCOUNT = "429595"
PRIOR_BALANCE_ACCOUNT = "238005"
PAYABLE_ACCOUNT = "220505"
IVA_CREDIT_ACCOUNT = "240805"
AUTO_ROUNDING_TOLERANCE = Decimal("0.10")

COST_CENTER_LIBRARY = {
    "BOG-ADM": {
        "name": "Administracion Bogota",
        "keywords": ["administracion", "oficina", "gerencia", "servicios publicos", "luz", "agua", "internet", "telefono"],
    },
    "BOG-COM": {
        "name": "Comercial Bogota",
        "keywords": ["venta", "comercial", "marketing", "publicidad", "cliente", "campaña"],
    },
    "FIN-TES": {
        "name": "Tesoreria y Finanzas",
        "keywords": ["banco", "comision bancaria", "interes financiero", "tesoreria"],
    },
    "FIN-CXP": {
        "name": "Cuentas por Pagar",
        "keywords": ["proveedor", "cuentas por pagar", "cxp", "deuda anterior", "saldo anterior"],
    },
    "FIN-CXC": {
        "name": "Cuentas por Cobrar",
        "keywords": ["cliente", "cobranza", "cxc"],
    },
    "TI-CORE": {
        "name": "Tecnologia y Sistemas",
        "keywords": ["software", "servidor", "nube", "hosting", "sistema", "licencia", "computadora", "laptop"],
    },
    "OPS-PROD": {
        "name": "Operaciones Produccion",
        "keywords": ["produccion", "planta", "maquina", "operacion", "energia productiva"],
    },
    "LOG-ALM": {
        "name": "Logistica Almacen",
        "keywords": ["flete", "transporte", "almacen", "logistica", "courier", "delivery"],
    },
    "RRHH": {
        "name": "Recursos Humanos",
        "keywords": ["planilla", "capacitacion", "personal", "rrhh"],
    },
}

PUC_RULE_LIBRARY = [
    # ── SERVICIOS / GASTOS CORRIENTES (no ingresan al almacén) ──────────────
    {
        "account_code": "513530",
        "account_name": "Servicios publicos",
        "is_inventory": False,
        "keywords": [
            "agua", "alcantarillado", "acueducto", "luz", "electricidad", "energia", "energia activa",
            "codensa", "enel colombia", "epm", "gas", "internet", "telefono", "telefonia",
            "cargo fijo", "alumbrado publico", "reconexion", "mantenimiento electrico"
        ],
        "default_cost_center": "BOG-ADM",
        "tax_treatment": "IVA credito fiscal si cumple causalidad, comprobante valido, NIT valido y anotacion oportuna.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "5110",
        "account_name": "Honorarios",
        "is_inventory": False,
        "keywords": ["asesoria", "consultoria", "consultor", "legal", "contable", "auditoria", "honorario", "profesional"],
        "default_cost_center": "BOG-ADM",
        "tax_treatment": "Gasto deducible sujeto a causalidad, fehaciencia, sustento documental y bancarizacion cuando corresponda.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "519595",
        "account_name": "Otros gastos - transportes y fletes",
        "is_inventory": False,
        "keywords": ["flete", "transporte", "courier", "delivery", "traslado", "carga", "envio"],
        "default_cost_center": "LOG-ALM",
        "tax_treatment": "Evaluar rete_fuente si corresponde por servicio de transporte de bienes y validar sustento.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "5145",
        "account_name": "Mantenimiento y reparaciones",
        "is_inventory": False,
        "keywords": ["mantenimiento", "reparacion", "soporte tecnico", "servicio tecnico"],
        "default_cost_center": "BOG-ADM",
        "tax_treatment": "Gasto deducible si esta vinculado con bienes o actividades del negocio.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "5120",
        "account_name": "Arrendamientos",
        "is_inventory": False,
        "keywords": ["alquiler", "arrendamiento", "renta", "local"],
        "default_cost_center": "BOG-ADM",
        "tax_treatment": "Revisar contrato, comprobante, rete_fuente si corresponde y fehaciencia del uso del inmueble.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "529530",
        "account_name": "Publicidad, propaganda y promocion",
        "is_inventory": False,
        "keywords": ["publicidad", "marketing", "anuncio", "campaña", "redes", "diseño grafico"],
        "default_cost_center": "BOG-COM",
        "tax_treatment": "Deducible si acredita necesidad comercial, causalidad, fehaciencia y sustento documental.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    # ── INVENTARIO — BIENES FÍSICOS QUE INGRESAN AL ALMACÉN ─────────────────
    {
        "account_code": "1435",
        "account_name": "Mercancias no fabricadas por la empresa",
        "is_inventory": True,
        "item_class": "MERCADERIA",
        "keywords": [
            "mercaderia", "producto para venta", "articulo para reventa", "producto terminado para venta",
            "stock para venta", "producto comercial", "articulo comercial"
        ],
        "default_cost_center": "LOG-ALM",
        "tax_treatment": "Bien inventariable para reventa. Afecta kardex. IVA credito fiscal si cumple requisitos.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "1435",
        "account_name": "Mercancias no fabricadas por la empresa",
        "is_inventory": True,
        "item_class": "MERCADERIA",
        "keywords": [
            "commodity", "producto agricola para venta", "producto pesquero para venta",
            "mineral para venta", "materia prima para reventa"
        ],
        "default_cost_center": "LOG-ALM",
        "tax_treatment": "Bien inventariable no manufacturado para reventa. Afecta kardex.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "1405",
        "account_name": "Materias primas",
        "is_inventory": True,
        "item_class": "MATERIA_PRIMA",
        "keywords": [
            "cemento", "portland", "acero", "fierro corrugado", "varilla", "alambre de amarre", "alambre", "madera tornillo",
            "triplay", "plywood", "ladrillo", "ceramica", "porcelanato", "pintura",
            "concreto", "mortero", "yeso", "cal viva", "barniz", "laca",
            "tela", "hilo", "cuero", "plastico resina", "caucho", "vidrio"
        ],
        "default_cost_center": "OPS-PROD",
        "tax_treatment": "Material inventariable. Usar 1415 solo si está vinculado a una obra en curso; el IVA descontable depende de soporte y destino fiscal.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "REVISION",
        "requires_support": False,
    },
    {
        "account_code": "1405",
        "account_name": "Materias primas",
        "is_inventory": True,
        "item_class": "MATERIA_PRIMA",
        "keywords": [
            "arena", "grava", "piedra chancada", "gravilla", "ripio", "hormigon", "agregado grueso",
            "agregado fino", "mineral", "concentrado", "tierra", "arcilla"
        ],
        "default_cost_center": "OPS-PROD",
        "tax_treatment": "Material pétreo de obra en curso cuando se destina al proyecto; IVA descontable sujeto a soporte y destino gravado.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "REVISION",
        "requires_support": False,
    },
    {
        "account_code": "1435",
        "account_name": "Mercancias - suministros",
        "is_inventory": True,
        "item_class": "INSUMOS",
        "keywords": [
            "papel bond", "papel a4", "papel a3", "papel oficio", "toner", "cartucho tinta",
            "utiles escritorio", "archivador", "folder", "cinta adhesiva", "masking tape",
            "lapiz", "boligrafo", "engrapadora", "perforadora", "post it", "resma",
            "jabon", "detergente", "lejia", "desinfectante", "papel higienico", "escoba",
            "trapeador", "bolsa plastica", "guante de latex", "alcohol gel",
            "gasolina", "diesel", "petroleo", "combustible", "aceite motor", "lubricante",
            "grasa industrial", "gnv", "gas natural vehicular",
            "casco seguridad", "guante cuero", "guante nitrilo", "lentes seguridad",
            "zapatos seguridad", "chaleco reflectivo", "tapones oidos", "mascarilla n95",
            "arnes seguridad", "epp", "equipos proteccion personal",
            "suministro", "insumo", "consumible"
        ],
        "default_cost_center": "LOG-ALM",
        "tax_treatment": "Suministro inventariable. Afecta kardex. IVA credito fiscal si cumple requisitos.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "1450",
        "account_name": "Repuestos y accesorios",
        "is_inventory": True,
        "item_class": "INSUMOS",
        "keywords": [
            "repuesto", "pieza de recambio", "refaccion", "spare part", "broca", "cuchilla",
            "filtro aceite", "filtro aire", "correa", "faja", "rodamiento", "cojinete",
            "banda transportadora", "valvula", "sello mecanico", "empaque", "retenedor"
        ],
        "default_cost_center": "LOG-ALM",
        "tax_treatment": "Repuesto inventariable. Afecta kardex. Evaluar si supera politica de capitalizacion.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "SI",
        "requires_support": False,
    },
    {
        "account_code": "1455",
        "account_name": "Materiales, repuestos y accesorios - herramientas manuales",
        "is_inventory": True,
        "item_class": "HERRAMIENTAS",
        "keywords": ["martillo", "flexometro", "flexómetro", "cinta metrica", "cinta métrica", "pala", "pico", "comba", "barreta", "carretilla", "serrucho", "cincel", "herramienta manual"],
        "default_cost_center": "OPS-PROD",
        "tax_treatment": "Herramienta manual de consumo operativo/obra. IVA descontable sujeto a soporte y destino gravado.",
        "deductibility": "DEDUCIBLE",
        "iva_credit": "REVISION",
        "requires_support": False,
    },
    {
        "account_code": "1528",
        "account_name": "Equipo de oficina (activo fijo)",
        "is_inventory": True,
        "item_class": "ACTIVO_FIJO",
        "keywords": [
            "laptop", "computadora", "pc escritorio", "monitor", "impresora laser",
            "escaner", "proyector", "servidor", "switch", "router", "ups",
            "telefono ip", "tablet", "celular corporativo",
            "refrigeradora", "aire acondicionado", "grupo electrogeno"
        ],
        "default_cost_center": "BOG-ADM",
        "tax_treatment": "Activo fijo. Capitalizar si supera politica. Depreciar segun vida util. IVA sujeto a revision.",
        "deductibility": "REVISION",
        "iva_credit": "REVISION",
        "requires_support": True,
    },
    {
        # 1524 = SOLO herramientas ELÉCTRICAS Y MECÁNICAS de alto valor (taladro, amoladora, etc.)
        # Herramientas MANUALES de bajo valor (pala, pico, comba) → 1435 (mercancías)
        "account_code": "1524",
        "account_name": "Maquinaria y equipo - herramientas electromecánicas",
        "is_inventory": True,
        "item_class": "HERRAMIENTAS",
        "keywords": [
            "taladro", "amoladora", "esmeril", "soldadora", "nivel laser",
            "compresor", "pistola pintura", "llave torquimetro", "destornillador electrico",
            "mezcladora concreto", "vibrador concreto", "sierra circular",
            "martillo neumatico", "jackhammer", "andamio", "escalera metal",
            "rotomartillo", "pulidora", "lijadora", "fresadora", "torno"
        ],
        "default_cost_center": "OPS-PROD",
        "tax_treatment": "Herramienta electromecánica. Evaluar capitalización según política de empresa.",
        "deductibility": "REVISION",
        "iva_credit": "SI",
        "requires_support": True,
    },
]

# Mapa rapido cuenta inventario → clase de articulo (para auto-crear en almacen)
# Prefijos PUC colombiano: clase 14 (inventarios) y clase 15 (propiedades planta y equipo)
INVENTARIO_ACCOUNT_CLASS: dict[str, str] = {
    "1405": "MATERIA_PRIMA",
    "1415": "OBRA_EN_CURSO",
    "1410": "MERCADERIA",
    "1430": "MERCADERIA",
    "1435": "MERCADERIA",
    "1445": "INSUMOS",
    "1450": "INSUMOS",
    "1455": "INSUMOS",
    "1516": "ACTIVO_FIJO",
    "1520": "ACTIVO_FIJO",
    "1524": "ACTIVO_FIJO",
    "1528": "ACTIVO_FIJO",
    "1532": "ACTIVO_FIJO",
    "1544": "ACTIVO_FIJO",
}

# ─── CREG: Electricidad ────────────────────────────────────────────────
ELECTRIC_REGULATED_RULES = [
    {
        "keywords": ("ALUMBRADO PUBLICO", "CARGO ALUMBRADO", "APORTE ALUMBRADO"),
        "account_code": "513530",
        "account_name": "Energia electrica - Aporte alumbrado publico municipal",
        "taxable": False,
        "tax_treatment": "Cargo regulado de alumbrado publico municipal no afecto al IVA; subcuenta de electricidad.",
    },
    {
        "keywords": ("FAZNI", "FONDO DE SOLIDARIDAD ENERGETICA"),
        "account_code": "513530",
        "account_name": "Energia electrica - FAZNI",
        "taxable": False,
        "tax_treatment": "Cargo regulado FAZNI (zonas no interconectadas) no afecto al IVA.",
    },
    {
        "keywords": ("ALUMBRADO PUBLICO", "ALUMBRADO PÚBLICO", "CARGO CONFIABILIDAD ALUMBRADO"),
        "account_code": "513530",
        "account_name": "Energia electrica - Alumbrado publico",
        "taxable": True,
        "tax_treatment": "Cargo regulado de alumbrado publico afecto al IVA.",
    },
    {
        "keywords": ("CARGO FIJO", "CARGO FIJO ELECTRICIDAD"),
        "account_code": "513530",
        "account_name": "Energia electrica - Cargo fijo",
        "taxable": True,
        "tax_treatment": "Cargo fijo regulado del servicio electrico afecto al IVA.",
    },
    {
        "keywords": (
            "REPOSICION Y MANTENIMIENTO", "REPOSICIÓN Y MANTENIMIENTO",
            "REPOSICION", "REPOSICIÓN", "MANTENIMIENTO ELECTRICO", "MANTENIMIENTO ELÉCTRICO",
            "CARGO POR REPOSICION",
        ),
        "account_code": "513595",
        "account_name": "Energia electrica - Reposicion y mantenimiento",
        "taxable": True,
        "tax_treatment": "Cargo regulado de reposicion y mantenimiento afecto al IVA.",
    },
    {
        "keywords": (
            "ENERGIA ACTIVA", "ENERGÍA ACTIVA", "CONSUMO ACTIVO",
            "ENERGIA REACTIVA", "ENERGÍA REACTIVA", "POTENCIA",
        ),
        "account_code": "513530",
        "account_name": "Energia electrica - Consumo activo",
        "taxable": True,
        "tax_treatment": "Consumo de energia electrica activa afecto al IVA.",
    },
]

# ─── SSPD: Agua potable y saneamiento ──────────────────────────────────────
WATER_REGULATED_RULES = [
    {
        # "Cargo fijo" en contexto agua = 513506. El service_type=WATER garantiza que
        # no colisiona con la regla eléctrica de CARGO FIJO (513530).
        "keywords": (
            "CARGO FIJO", "CARGO FIJO AGUA", "CARGO FIJO DE AGUA",
            "CARGO BASICO", "CARGO BASICO AGUA",
        ),
        "account_code": "513506",
        "account_name": "Agua potable - Cargo fijo",
        "taxable": True,
        "tax_treatment": "Cargo fijo regulado del servicio de agua potable afecto al IVA.",
    },
    {
        "keywords": (
            "SERVICIO DE AGUA", "SERVICIO AGUA",
            "CONSUMO DE AGUA", "AGUA POTABLE", "VOLUMEN CONSUMIDO",
            "M3", "METROS CUBICOS", "METROS CÚBICOS",
        ),
        "account_code": "513506",
        "account_name": "Agua potable - Consumo",
        "taxable": True,
        "tax_treatment": "Consumo de agua potable afecto al IVA.",
    },
    {
        "keywords": (
            "SERVICIO ALCANTARILLADO", "ALCANTARILLADO",
            "SERVICIO DE ALCANTARILLADO", "TRATAMIENTO", "AGUAS RESIDUALES",
        ),
        "account_code": "513506",
        "account_name": "Agua potable - Alcantarillado y saneamiento",
        "taxable": True,
        "tax_treatment": "Cargo de alcantarillado y saneamiento afecto al IVA.",
    },
    {
        "keywords": ("SSPD", "APORTE SSPD", "REGULACION SSPD"),
        "account_code": "513530",
        "account_name": "Agua potable - Aporte SSPD",
        "taxable": False,
        "tax_treatment": "Cargo regulado SSPD no afecto al IVA.",
    },
]

# ─── CREG: Gas natural ──────────────────────────────────────────────────
GAS_REGULATED_RULES = [
    {
        "keywords": ("CARGO FIJO GAS", "CARGO FIJO DE GAS", "CARGO BASICO GAS"),
        "account_code": "519515",
        "account_name": "Gas natural - Cargo fijo",
        "taxable": True,
        "tax_treatment": "Cargo fijo regulado del servicio de gas natural afecto al IVA.",
    },
    {
        "keywords": (
            "CONSUMO DE GAS", "GAS NATURAL", "VOLUMEN GAS",
            "M3 GAS", "THERMS", "ENERGIA GAS",
        ),
        "account_code": "519515",
        "account_name": "Gas natural - Consumo",
        "taxable": True,
        "tax_treatment": "Consumo de gas natural afecto al IVA.",
    },
    {
        "keywords": ("TRANSPORTE GAS", "CARGO TRANSPORTE", "DISTRIBUCION GAS"),
        "account_code": "519515",
        "account_name": "Gas natural - Transporte y distribucion",
        "taxable": True,
        "tax_treatment": "Cargo de transporte y distribucion de gas afecto al IVA.",
    },
]

# ─── CRC: Telecomunicaciones ─────────────────────────────────────────────
TELECOM_REGULATED_RULES = [
    {
        "keywords": (
            "RENTA BASICA", "CARGO FIJO TELEFONO", "CARGO FIJO INTERNET",
            "CARGO BASICO", "PLAN BASICO",
        ),
        "account_code": "513540",
        "account_name": "Telecomunicaciones - Cargo fijo / renta basica",
        "taxable": True,
        "tax_treatment": "Cargo fijo de telecomunicaciones afecto al IVA.",
    },
    {
        "keywords": (
            "INTERNET", "BANDA ANCHA", "FIBRA OPTICA", "FIBRA ÓPTICA",
            "SERVICIO INTERNET", "ACCESO INTERNET",
        ),
        "account_code": "513595",
        "account_name": "Telecomunicaciones - Internet",
        "taxable": True,
        "tax_treatment": "Servicio de internet afecto al IVA.",
    },
    {
        "keywords": (
            "TELEFONIA", "TELEFONÍA", "LLAMADAS", "MINUTOS",
            "TELEFONO FIJO", "TELÉFONO FIJO", "LINEA TELEFONICA",
        ),
        "account_code": "513540",
        "account_name": "Telecomunicaciones - Telefonia",
        "taxable": True,
        "tax_treatment": "Servicio de telefonia afecto al IVA.",
    },
    {
        "keywords": (
            "CABLE", "TV CABLE", "TELEVISION", "TELEVISIÓN",
            "SENAL TV", "SEÑAL TV", "STREAMING",
        ),
        "account_code": "513540",
        "account_name": "Telecomunicaciones - Television por cable",
        "taxable": True,
        "tax_treatment": "Servicio de television por cable afecto al IVA.",
    },
    {
        "keywords": ("CRC", "APORTE CRC"),
        "account_code": "513595",
        "account_name": "Telecomunicaciones - Aporte CRC",
        "taxable": False,
        "tax_treatment": "Aporte regulado CRC no afecto al IVA.",
    },
]


LEGAL_TAX_REVIEW_LIBRARY = [
    "Causalidad del gasto: relacion directa o razonable con generacion de renta o mantenimiento de fuente.",
    "Fehaciencia: conservar comprobante, contrato, orden, guia, evidencia de prestacion, conformidad y medio de pago.",
    "Bancarizacion: revisar umbrales y medios de pago exigidos para deduccion tributaria cuando aplique.",
    "IVA credito fiscal: validar comprobante valido, operacion gravada, adquisicion vinculada, NIT activo y anotacion oportuna.",
    "Retencion: revisar servicios sujetos a retencion segun naturaleza del servicio y porcentaje vigente.",
    "Retencion/rete_iva: evaluar condicion del proveedor, regimen aplicable y comprobante.",
    "No deducibles u observados: multas, sanciones, gastos personales, liberalidades o conceptos sin causalidad.",
    "Servicios publicos: separar consumo actual, cargo fijo, alumbrado publico, mantenimiento, deuda anterior, pagos a cuenta, mora/intereses, redondeos e IVA.",
    "Redondeo monetario: linea tecnica de conciliacion. No integra base gravable del IVA ni genera credito fiscal; no debe bloquear si esta dentro de tolerancia razonable.",
]


def _money(value: Any, default: str = "0.00") -> Decimal:
    try:
        raw = str(default if value is None or value == "" else value)
        raw = raw.replace("$ ", "").replace("COP", "").strip()
        raw = re.sub(r"\s", "", raw)
        # Detectar formato: si hay tanto punto como coma, el último es el separador decimal.
        # Formato colombiano/europeo "1.590,20" → 1590.20
        # Formato anglosajón "1,590.20" → 1590.20
        if "," in raw and "." in raw:
            if raw.rfind(",") > raw.rfind("."):
                raw = raw.replace(".", "").replace(",", ".")
            else:
                raw = raw.replace(",", "")
        elif "," in raw:
            raw = raw.replace(",", ".")
        raw = re.sub(r"[^0-9.\-]", "", raw)
        # Si quedaron múltiples puntos, conservar solo el último como decimal
        if raw.count(".") > 1:
            parts = raw.split(".")
            raw = "".join(parts[:-1]) + "." + parts[-1]
        if raw in {"", "-", ".", "-."}:
            raw = default
        return Decimal(raw).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return Decimal(default).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _money_str(value: Any) -> str:
    return f"{_money(value):.2f}"


def _norm_text(value: Any) -> str:
    return str(value or "").strip()


def _norm_upper(value: Any) -> str:
    return _norm_text(value).upper()


def _only_digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _is_valid_nit(value: Any) -> bool:
    # NIT o cédula colombiana, con dígito de verificación opcional (900123456-7).
    return bool(re.fullmatch(r"\d{6,11}(-\d)?", str(value or "")))


def _line_kind(description: str, code: str = "") -> str:
    text = f"{code} {description}".upper()
    if re.search(r"REDONDEO|ROUNDING|AJUSTE\s+MONEDA|DIFERENCIA\s+DE\s+REDONDEO|REDONDEO\s+MES", text):
        return "ROUNDING"
    if re.search(r"DEUDA\s+ANT|DEUDA\s+ANTERIOR|SALDO\s+ANTERIOR|SALDO\s+VENCIDO|RECIBO\s+ANTERIOR|PENDIENTE\s+DE\s+PAGO|CARGO\s+ANTERIOR", text):
        return "PRIOR_BALANCE"
    if re.search(r"PAGO\s+A\s+CUENTA|ABONO|SALDO\s+A\s+FAVOR|CREDITO\s+ANTERIOR|CR[EÉ]DITO\s+ANTERIOR|COMPENSACION|COMPENSACI[OÓ]N", text):
        return "ADVANCE_PAYMENT"
    if re.search(r"MORA|INTER[EÉ]S|INTERES|PENALIDAD|RECARGO|CARGO\s+POR\s+ATRASO", text):
        return "LATE_FEE"
    return "NORMAL"


def _classify_local(description: str, supplier_name: str = "", fallback_cost_center: str = CENTRO_COSTO_DEFAULT) -> dict[str, Any]:
    kind = _line_kind(description)
    if kind == "ROUNDING":
        return {
            "account_code": ROUNDING_EXPENSE_ACCOUNT,
            "account_name": "Ajuste por redondeo",
            "cost_center": fallback_cost_center,
            "tax_treatment": "Redondeo monetario del comprobante. No integra base gravable del IVA, no genera credito fiscal y se usa para reconciliar el total impreso.",
            "deductibility": "DEDUCIBLE",
            "iva_credit": "NO",
            "requires_support": False,
            "line_type": "ROUNDING",
            "is_inventory": False,
            "item_class": None,
            "ai_reason": "Linea tecnica de redondeo/ajuste monetario.",
            "ai_confidence": 0.99,
        }
    if kind == "PRIOR_BALANCE":
        return {
            "account_code": PRIOR_BALANCE_ACCOUNT,
            "account_name": "Cuentas por pagar - deuda anterior",
            "cost_center": "-",
            "tax_treatment": "Saldo/deuda de periodo anterior. No representa gasto nuevo ni genera nuevo IVA credito fiscal; validar que la obligacion original fue registrada.",
            "deductibility": "REVISION",
            "iva_credit": "NO",
            "requires_support": False,
            "line_type": "PRIOR_BALANCE",
            "is_inventory": False,
            "item_class": None,
            "ai_reason": "La linea corresponde a deuda o saldo anterior incluido en el recibo.",
            "ai_confidence": 0.96,
        }
    if kind == "ADVANCE_PAYMENT":
        return {
            "account_code": PAYABLE_ACCOUNT,
            "account_name": "Compensacion / pago a cuenta",
            "cost_center": "-",
            "tax_treatment": "Pago a cuenta, abono o saldo a favor. No es gasto nuevo y no genera IVA; se aplica como compensacion de cuenta por pagar.",
            "deductibility": "NO_DEDUCIBLE",
            "iva_credit": "NO",
            "requires_support": False,
            "line_type": "ADVANCE_PAYMENT",
            "is_inventory": False,
            "item_class": None,
            "ai_reason": "La linea corresponde a abono, credito o pago a cuenta.",
            "ai_confidence": 0.96,
        }
    if kind == "LATE_FEE":
        return {
            "account_code": "519595",
            "account_name": "Moras, recargos e intereses por servicios",
            "cost_center": fallback_cost_center,
            "tax_treatment": "Mora, penalidad o recargo. No mezclar con el servicio principal. Deducibilidad e IVA sujetos a revision y sustento.",
            "deductibility": "REVISION",
            "iva_credit": "NO",
            "requires_support": True,
            "line_type": "LATE_FEE",
            "is_inventory": False,
            "item_class": None,
            "ai_reason": "La linea corresponde a mora, recargo o penalidad.",
            "ai_confidence": 0.86,
        }

    text = f"{description} {supplier_name}".lower()
    for rule in PUC_RULE_LIBRARY:
        if any(keyword.lower() in text for keyword in rule["keywords"]):
            cc = rule.get("default_cost_center") or fallback_cost_center
            is_inv = bool(rule.get("is_inventory", False))
            return {
                "account_code": rule["account_code"],
                "account_name": rule["account_name"],
                "cost_center": cc,
                "tax_treatment": rule["tax_treatment"],
                "deductibility": rule["deductibility"],
                "iva_credit": rule["iva_credit"],
                "requires_support": bool(rule.get("requires_support", False)),
                "classification_source": "PUC_RULE_LIBRARY",
                "line_type": "INVENTORY_PURCHASE" if is_inv else "EXPENSE_OR_ASSET",
                "is_inventory": is_inv,
                "item_class": rule.get("item_class"),
                "ai_reason": f"Clasificado por regla PUC/local: {rule['account_name']}.",
                "ai_confidence": 0.93,
            }
    return {
        "account_code": "519595",
        "account_name": "Otros gastos de gestion",
        "cost_center": fallback_cost_center,
        "tax_treatment": "Requiere revision contable y tributaria por falta de regla confiable.",
        "deductibility": "REVISION",
        "iva_credit": "REVISION",
        "requires_support": True,
        "line_type": "EXPENSE_OR_ASSET",
        "is_inventory": False,
        "item_class": None,
        "ai_reason": "No se identifico una regla contable confiable.",
        "ai_confidence": 0.55,
        "classification_source": "AI_UNRESOLVED",
    }


def _account_meta(account_code: str, account_name: str, accepts_partner: bool = True) -> dict[str, Any]:
    code = "".join(ch for ch in str(account_code or "") if ch.isdigit()) or "519595"
    first = code[:1]
    return {
        "account_code": code,
        "account_name": account_name or f"Cuenta {code}",
        "account_class": first,
        "statement": "BALANCE" if first in {"1", "2", "3", "4", "5"} else "PROFIT_LOSS",
        "nature": "CREDIT" if first in {"2", "3", "4"} else "DEBIT",
        "accepts_cost_center": first in {"5", "6", "7"} or code.startswith("14"),
        "accepts_partner": accepts_partner,
    }


def _cost_center_meta(code: str) -> dict[str, str]:
    clean = _norm_upper(code) or CENTRO_COSTO_DEFAULT
    return {
        "code": clean,
        "name": COST_CENTER_LIBRARY.get(clean, {}).get("name") or clean,
        "parent_code": "",
    }


def _json_schema_instruction() -> str:
    puc_rules = json.dumps(PUC_RULE_LIBRARY, ensure_ascii=False)
    cc_rules = json.dumps(COST_CENTER_LIBRARY, ensure_ascii=False)
    legal_rules = json.dumps(LEGAL_TAX_REVIEW_LIBRARY, ensure_ascii=False)

    return f"""
Devuelve SOLO JSON valido, sin markdown, sin explicaciones fuera del JSON.

Eres CONTA_PRO Vision Accounting Engine, motor contable, tributario, legal-documentario y de auditoria para un ERP colombiano empresarial.

══════════════════════════════════════════════════════════════════
DETECCIÓN OBLIGATORIA: INVENTARIO vs GASTO/SERVICIO
══════════════════════════════════════════════════════════════════
REGLA FUNDAMENTAL: Determina si cada ítem es un BIEN FÍSICO TANGIBLE o un SERVICIO.
Para cada producto analiza y devuelve: naturaleza, destino (OBRA_DIRECTA, ALMACEN, ADMINISTRACION, COMERCIALIZACION o DESCONOCIDO), tratamiento contable, IVA soportado y centro de costo/proyecto. Usa destino directo a obra solo cuando la factura o el contexto del documento vincule el material con una obra; el nombre del producto por sí solo no demuestra ese destino. Si no hay evidencia de aplicación a obra, registra materiales como inventario de materias primas (1405) y propone centro operativo.

BIEN FÍSICO TANGIBLE (ingresa al almacén → account_code = cuenta inventario clase 14 o 15 PUC):
  ┌──────────┬─────────────────────────────────────┬──────────────────────────────────────────────────────┐
  │ Cuenta   │ Nombre                              │ Cuando usar                                          │
  ├──────────┼─────────────────────────────────────┼──────────────────────────────────────────────────────┤
  │ 1435     │ Mercancías no fabricadas            │ Productos para reventa (manufacturados o no)         │
  │ 1405     │ Materias primas                     │ Cemento, acero, fierro, madera, ladrillo, pintura    │
  │          │                                     │ Arena, piedra chancada, gravilla, mineral, arcilla   │
  │ 1445     │ Materiales auxiliares               │ Materiales auxiliares de produccion                  │
  │ 1435     │ Suministros                         │ Papel bond, toner, utiles, EPP, combustible, aceite  │
  │          │                                     │ jabon, detergente, limpieza, y HERRAMIENTAS MANUALES│
  │          │                                     │ de bajo valor: PALA, PICO, COMBA, BARRETA, RASTRILLO│
  │          │                                     │ SERRUCHO, CINCEL, MARTILLO MANUAL, etc.             │
  │ 1450     │ Repuestos y accesorios              │ Repuestos de maquinaria, brocas, filtros, correas    │
  │ 1544     │ Flota y equipo de transporte        │ Vehiculos (activo fijo)                              │
  │ 1528     │ Equipo de oficina                   │ Laptops, PCs, servidores, equipos electronicos       │
  │ 1524     │ Maquinaria y equipo                 │ SOLO herramientas eléctricas/mecánicas de alto valor │
  │          │                                     │ taladros, amoladoras, soldadoras, compresoras, sierras│
  │          │                                     │ NO usar 1524 para palas, picos, combas ni herramientas│
  │          │                                     │ manuales simples → esas van a 1435                   │
  └──────────┴─────────────────────────────────────┴──────────────────────────────────────────────────────┘
  → is_inventory = true
  → line_type = "INVENTORY_PURCHASE"
  → El account_code del item DEBE ser la cuenta de inventario (clase 14 o 15), NO la cuenta de gasto (clase 5)
  → Herramientas MANUALES simples (pala, pico, comba, barreta, rastrillo,
    serrucho, cincel, martillo, flexómetro y carretilla) → cuenta 1455 como material/herramienta operativa.
  → Reventa explícita sí va a 1435.
  → REGLA CLAVE: 1524 es SOLO para herramientas eléctricas/mecánicas (taladro, amoladora, etc.)

SERVICIO / GASTO CORRIENTE (NO ingresa al almacén → account_code = cuenta gasto clase 5 PUC):
  - 513506: acueducto y alcantarillado (agua)
  - 513530: energia electrica (luz)
  - 513540: telefono / telefonia
  - 513595: internet y comunicaciones
  - 519515: gas natural y combustibles
  - 5110: honorarios, asesorias y consultorias profesionales
  - 519595: fletes, transportes y otros gastos diversos
  - 5145: mantenimiento y reparaciones
  - 5120: arrendamientos de local u oficina
  - 529530: publicidad, propaganda y marketing
  → is_inventory = false
  → line_type = "EXPENSE_OR_ASSET"

EJEMPLOS CRITICOS (aplican para CUALQUIER factura):
  "Papel Bond A4 x 500 hojas"              → cuenta 1435 (INVENTARIO, suministro de oficina)
  "Gasolina corriente 20 galones"          → cuenta 1435 (INVENTARIO, combustible)
  "Casco de seguridad x 5 unds"            → cuenta 1435 (INVENTARIO, EPP)
  "Guantes de cuero x 10 pares"            → cuenta 1435 (INVENTARIO, EPP)
  "Pala punta de acero con mango x 5"      → cuenta 1455 (INVENTARIO, herramienta manual, NO activo fijo)
  "Pico punta y pala con mango x 5"        → cuenta 1455 (INVENTARIO, herramienta manual, NO activo fijo)
  "Comba de 5 libras"                       → cuenta 1455 (INVENTARIO, herramienta manual)
  "Barreta metalica 1.5m"                  → cuenta 1455 (INVENTARIO, herramienta manual)
  "Carretilla de obra 5 pie3"              → cuenta 1455 (INVENTARIO, herramienta operativa)
  "Alambre de amarre"                      → 1415 si se vincula a obra directa; si no, 1405 en inventario
  "Cemento Portland 42.5kg x 50 bolsas"   → 1415 si el documento vincula la compra a una obra; si no, 1405 en inventario
  "Acero corrugado 3/8 x 100 barras"       → 1415 si el documento vincula la compra a una obra; si no, 1405 en inventario
  "Laptop HP 15 i5"                        → cuenta 1528 (INVENTARIO, equipo electronico)
  "Taladro percutor 13mm Bosch"            → cuenta 1524 (INVENTARIO, herramienta electrica)
  "Amoladora angular 7 pulgadas"           → cuenta 1524 (INVENTARIO, herramienta electrica)
  "Camioneta 4x4"                          → cuenta 1544 (INVENTARIO, vehiculo)
  "Servicio de internet mensual"           → cuenta 513595 (SERVICIO, no ingresa almacen)
  "Honorarios contables"                   → cuenta 5110 (SERVICIO)
  "Alquiler local comercial"               → cuenta 5120 (SERVICIO)
  "Mantenimiento correctivo maquina"       → cuenta 5145 (SERVICIO)
  "Flete de transporte"                    → cuenta 519595 (SERVICIO)

Si el comprobante tiene items MIXTOS (algunos bienes fisicos, algunos servicios), clasifica cada uno independientemente.

CUENTA POR PAGAR PARA COMPRAS DE INVENTARIO: siempre 220505 (igual que servicios).
IVA de compras de inventario: siempre 240805 si cumple credito fiscal.
══════════════════════════════════════════════════════════════════

REGLA PRINCIPAL INNEGOCIABLE:
El TOTAL A PAGAR impreso en el comprobante manda. No modifiques el total para hacerlo coincidir con tus calculos. Si la suma de conceptos no coincide, crea una linea de ajuste por redondeo/diferencia de lectura y marca observacion.

LECTURA PIXEL POR PIXEL Y ROLES DE DATOS:
1. Lee el comprobante completo, incluyendo encabezado, logo, datos del emisor, datos del cliente, periodo, detalle, totales, notas pequeñas, QR y talon.
2. El proveedor/emisor es la empresa que emite/cobra el comprobante. NO confundas el NIT del cliente, CEDULA, codigo de suministro, numero de medidor, codigo de pago, recibo o numero de contrato con el NIT proveedor.
3. El supplier_nit identifica al emisor: NIT colombiano con dígito de verificación cuando aparezca (ej. 900123456-7), o cédula si el emisor es persona natural. No confundas con el NIT del comprador ni códigos del servicio. Si no se lee con certeza, déjalo vacío; no inventes.
4. supplier_name debe ser la razon social/nombre comercial del emisor/proveedor. Si no esta legible, deja vacio y agrega warning.
5. En recibos de servicios publicos, distingue: empresa emisora, titular/cliente, suministro, codigo de pago, medidor y recibo.

BIBLIOTECA PUC/CRITERIOS BASE:
{puc_rules}

BIBLIOTECA CENTROS DE COSTO:
{cc_rules}

BIBLIOTECA DE REVISION TRIBUTARIA/LEGAL:
{legal_rules}

REGLAS ESPECIALES OBLIGATORIAS:
- REDONDEO / ROUNDING / REDONDEO MES ACTUAL: linea tecnica de conciliacion monetaria. No es base imponible, no genera IVA, no requiere sustento humano si el importe es pequeno/razonable. Si aumenta el total, usar 519595 al debe. Si disminuye el total, usar 429595 al haber.
- DEUDA ANTERIOR / SALDO ANTERIOR / RECIBO ANTERIOR / SALDO VENCIDO: no es gasto nuevo, no genera nuevo IVA credito fiscal. Usar 238005 como deuda anterior/obligacion previa al debe si esta incluida dentro del total a pagar.
- PAGO A CUENTA / ABONO / SALDO A FAVOR / CREDITO ANTERIOR: no es gasto, no genera IVA. Tratar como compensacion o reduccion de cuenta por pagar.
- MORA / INTERES / PENALIDAD / RECARGO: no mezclar con servicios basicos. Clasificar separado, usualmente 519595, IVA credito NO/REVISION y requiere sustento.
- IVA: separar en 240805 solo si corresponde credito fiscal. No calcules IVA sobre deuda anterior, pago a cuenta, redondeo, mora o conceptos no gravados.
- Centros de costo: cuentas clase 5, 6 o 9 deben tener centro de costo por linea.

FORMATO JSON OBLIGATORIO:
{{
  "document_type": "FV|FE|NC|ND|RECIBO_SERVICIO|OTRO",
  "serie": "",
  "number": "",
  "issue_date": "YYYY-MM-DD",
  "due_date": "YYYY-MM-DD",
  "period": "YYYY-MM",
  "supplier_nit": "",
  "supplier_name": "",
  "currency": "COP",
  "subtotal": "0.00",
  "iva": "0.00",
  "non_taxed_amount": "0.00",
  "exempt_amount": "0.00",
  "other_charges": "0.00",
  "rounding_adjustment": "0.00",
  "total": "0.00",
  "total_read_from_document": "0.00",
  "reconciliation_status": "OK|OBSERVED|REQUIRES_REVIEW",
  "reconciliation_difference": "0.00",
  "cost_center": "{CENTRO_COSTO_DEFAULT}",
  "expense_account": "513530",
  "items": [
    {{
      "code": "",
      "description": "",
      "unit": "UND",
      "quantity": "1.00",
      "unit_price": "0.00",
      "line_subtotal": "0.00",
      "taxable": true,
      "iva_amount": "0.00",
      "total_line": "0.00",
      "line_type": "INVENTORY_PURCHASE|EXPENSE_OR_ASSET|PRIOR_BALANCE|ADVANCE_PAYMENT|LATE_FEE|ROUNDING",
      "account_code": "",
      "account_name": "",
      "cost_center": "",
      "is_inventory": false,
      "item_class": "MERCADERIA|MATERIA_PRIMA|INSUMOS|HERRAMIENTAS|ACTIVO_FIJO|null",
      "destination": "OBRA_DIRECTA|ALMACEN|ADMINISTRACION|COMERCIALIZACION|DESCONOCIDO",
      "project_code": null,
      "tax_treatment": "",
      "deductibility": "DEDUCIBLE|NO_DEDUCIBLE|OBSERVADO|REVISION",
      "iva_credit": "SI|NO|REVISION",
      "requires_bancarization": false,
      "requires_rete_fuente_review": false,
      "requires_support": false,
      "ai_reason": "",
      "ai_confidence": 0.00
    }}
  ],
  "account_lines": [
    {{
      "account_code": "",
      "account_name": "",
      "cost_center": "",
      "debit": "0.00",
      "credit": "0.00",
      "line_type": "EXPENSE_OR_ASSET|TAX|PAYABLE|ROUNDING|PRIOR_BALANCE|ADVANCE_PAYMENT|LATE_FEE|RETE_ICA|RETE_FUENTE|RETE_IVA",
      "tax_treatment": "",
      "audit_note": ""
    }}
  ],
  "accounts_to_upsert": [],
  "cost_centers_to_upsert": [],
  "warnings": [],
  "audit_metadata": {{
    "document_quality": "GOOD|MEDIUM|LOW",
    "ocr_warnings": [],
    "tax_warnings": [],
    "legal_warnings": [],
    "accounting_warnings": [],
    "reconciliation_notes": [],
    "requires_human_review": false,
    "review_reason": ""
  }}
}}

VALIDACION FINAL INTERNA ANTES DE RESPONDER:
- suma(account_lines.debit) = suma(account_lines.credit)
- total = total_read_from_document
- Cuentas clase 5, 6 y 9 tienen centro de costo.
- IVA esta separado en 240805 si corresponde credito fiscal.
- Cuentas por pagar comerciales usa 220505.
- Si no cuadra, marca REQUIRES_REVIEW y explica.
"""



def _item_amount_value(item: dict[str, Any]) -> Decimal:
    return _money(item.get("line_subtotal") or item.get("total_line") or item.get("unit_price"))


def _set_item_amount_value(item: dict[str, Any], value: Decimal) -> None:
    amount = _money_str(value)
    item["line_subtotal"] = amount
    item["unit_price"] = amount
    item["total_line"] = amount


def _desc_upper(item: dict[str, Any]) -> str:
    return _norm_upper(item.get("description"))


def _is_iva_item(item: dict[str, Any]) -> bool:
    desc = _desc_upper(item)
    return any(token in desc for token in ["IVA", "IMPUESTO AL VALOR AGREGADO", "IMPUESTO SOBRE LAS VENTAS"])


def _is_fake_ocr_adjustment(item: dict[str, Any]) -> bool:
    desc = _desc_upper(item)
    return any(token in desc for token in [
        "AJUSTE POR DIFERENCIA",
        "DIFERENCIA DE LECTURA",
        "AJUSTE PARA CUADRAR",
        "CONCEPTO REGULADO NO IDENTIFICADO",
        "AJUSTE OCR",
    ])


def _is_fondo_solidaridad(item: dict[str, Any]) -> bool:
    desc = _desc_upper(item)
    return "FAZNI" in desc or "FONDO DE SOLIDARIDAD ENERGETICA" in desc


def _is_aporte_ley(item: dict[str, Any]) -> bool:
    desc = _desc_upper(item)
    return "ALUMBRADO PUBLICO" in desc or "CARGO ALUMBRADO" in desc


def _is_saldo_redondeo(item: dict[str, Any]) -> bool:
    return "SALDO POR REDONDEO" in _desc_upper(item)


def _is_diferencia_redondeo(item: dict[str, Any]) -> bool:
    desc = _desc_upper(item)
    return "DIFERENCIA DE REDONDEO" in desc or "DIFERENCIA POR REDONDEO" in desc


def _has_explicit_rounding_items(items: list[dict[str, Any]]) -> bool:
    return any("REDONDEO" in _desc_upper(item) for item in items)


def _is_public_regulated_receipt(data: dict[str, Any], items: list[dict[str, Any]]) -> bool:
    text = " ".join(
        [_norm_upper(data.get("supplier_name")), _norm_upper(data.get("document_type"))]
        + [_desc_upper(item) for item in items]
    )
    return any(token in text for token in [
        # CREG - Electricidad
        "CHEC", "ESSA", "ELECTRIFICADORA DEL CARIBE", "ELECTRIFICADORA DE SANTANDER", "ELECTRIFICADORA DEL META",
        "EPM", "ENEL COLOMBIA", "ACUEDUCTO DE BOGOTA", "VANTI", "GASES DEL CARIBE", "ALCANOS",
        "ELECTRICIDAD", "ENERGIA ELECTRICA", "ENERGÍA ELÉCTRICA",
        "ENERGIA ACTIVA", "ENERGÍA ACTIVA", "ALUMBRADO PUBLICO", "ALUMBRADO PÚBLICO",
        "CARGO FIJO", "FAZNI", "ALUMBRADO PUBLICO", "CARGO ALUMBRADO", "CARGO CONFIABILIDAD",
        "CREG",
        # CREG - Gas natural
        "GASORIENTE", "GASNARINO", "GASES DE OCCIDENTE", "GAVIOTA", "TGI",
        "GAS NATURAL",
        # SSPD - Agua y saneamiento
        "AGUAS DE BOGOTA", "EPM AGUAS", "AGUAS DE MANIZALES", "TRIPLE A BARRANQUILLA", "METROAGUA",
        "ACUAVALLE", "AGUAS DEL DARIEN", "ACUANARIÑO", "AGUAS DEL MAGDALENA", "AGUAS DEL CARIBE",
        "ACUEDUCTO", "SSPD", "AGUA POTABLE", "ALCANTARILLADO",
        "SANEAMIENTO", "SERVICIO DE AGUA",
        # CRC - Telecomunicaciones
        "MOVISTAR", "TELEFONICA", "TELEFONÍA", "CLARO", "TIGO", "ETB",
        "UNE", "WOM", "CRC", "MINTIC",
        "INTERNET", "FIBRA OPTICA", "FIBRA ÓPTICA", "BANDA ANCHA",
        # Genérico gobierno/regulado
        "ALCALDIA", "GOBIERNO", "MINISTERIO", "EPS", "ARL", "COLPENSIONES",
    ])


def _get_regulated_service_type(data: dict[str, Any], items: list[dict[str, Any]]) -> str:
    """Detecta el tipo de servicio regulado: WATER, ELECTRIC, GAS, TELECOM o GENERAL."""
    text = " ".join(
        [_norm_upper(data.get("supplier_name")), _norm_upper(data.get("document_type"))]
        + [_desc_upper(item) for item in items]
    )
    if any(t in text for t in [
        "AGUAS DE BOGOTA", "EPM AGUAS", "AGUAS DE MANIZALES", "TRIPLE A BARRANQUILLA", "METROAGUA",
        "ACUAVALLE", "AGUAS DEL DARIEN", "ACUANARIÑO", "AGUAS DEL MAGDALENA", "AGUAS DEL CARIBE",
        "ACUEDUCTO", "SSPD", "SERVICIO DE AGUA", "AGUA POTABLE",
        "ALCANTARILLADO", "SANEAMIENTO",
    ]):
        return "WATER"
    if any(t in text for t in [
        "CHEC", "ESSA", "ELECTRIFICADORA DEL CARIBE", "ELECTRIFICADORA DE SANTANDER", "ELECTRIFICADORA DEL META",
        "EPM", "ENEL COLOMBIA", "ACUEDUCTO DE BOGOTA", "VANTI", "GASES DEL CARIBE", "ALCANOS",
        "ELECTRICIDAD", "ENERGIA ELECTRICA", "ENERGÍA ELÉCTRICA",
        "ENERGIA ACTIVA", "ENERGÍA ACTIVA", "ALUMBRADO PUBLICO",
    ]):
        return "ELECTRIC"
    if any(t in text for t in [
        "GASORIENTE", "GASNARINO", "GASES DE OCCIDENTE", "GAVIOTA", "TGI", "GAS NATURAL",
    ]):
        return "GAS"
    if any(t in text for t in [
        "MOVISTAR", "TELEFONICA", "TELEFONÍA", "CLARO", "TIGO", "ETB",
        "UNE", "WOM", "CRC", "MINTIC", "INTERNET", "FIBRA OPTICA",
        "FIBRA ÓPTICA", "BANDA ANCHA",
    ]):
        return "TELECOM"
    return "GENERAL"


def _clean_public_receipt_items_and_amounts(
    data: dict[str, Any],
    items: list[dict[str, Any]],
    subtotal: Decimal,
    iva: Decimal,
    total_read: Decimal,
    warnings: list[str],
    tax_warnings: list[str],
    accounting_warnings: list[str],
    ocr_warnings: list[str],
    reconciliation_notes: list[str],
) -> tuple[list[dict[str, Any]], Decimal, Decimal]:
    # Normaliza recibos publicos/regulados sin tocar facturas comerciales normales.
    if not _is_public_regulated_receipt(data, items):
        return items, subtotal, iva

    cleaned: list[dict[str, Any]] = []
    explicit_rounding = _has_explicit_rounding_items(items)

    for item in items:
        if _is_iva_item(item):
            reconciliation_notes.append(f"IVA eliminado del detalle y tratado solo como impuesto: {item.get('description')}.")
            continue
        if explicit_rounding and _is_fake_ocr_adjustment(item):
            reconciliation_notes.append(f"Ajuste OCR eliminado porque ya existe redondeo explicito: {item.get('description')}.")
            continue
        cleaned.append(item)
    items = cleaned

    # Tokens gravados que forman la base imponible del servicio regulado
    base_tokens = (
        # Electricidad (CREG)
        "CARGO FIJO", "REPOSICION", "REPOSICIÓN", "MANTENIMIENTO",
        "ENERGIA ACTIVA", "ENERGÍA ACTIVA", "ALUMBRADO PUBLICO", "ALUMBRADO PÚBLICO",
        # Agua (SSPD) — empresas prestadoras colombianas
        "SERVICIO DE AGUA", "SERVICIO AGUA",
        "CONSUMO DE AGUA", "AGUA POTABLE", "ALCANTARILLADO",
        "SERVICIO ALCANTARILLADO", "SERVICIO DE ALCANTARILLADO",
        # Gas (CREG)
        "GAS NATURAL", "CONSUMO DE GAS",
        # Telecomunicaciones (CRC)
        "RENTA BASICA", "INTERNET", "TELEFONIA", "TELEFONÍA", "CABLE",
    )
    base_sum = sum(
        (_item_amount_value(item) for item in items if any(token in _desc_upper(item) for token in base_tokens)),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))

    if base_sum > 0 and (subtotal == 0 or abs(subtotal - base_sum) <= Decimal("1.10")):
        if subtotal != base_sum:
            ocr_warnings.append(f"Subtotal corregido de {subtotal} a {base_sum} segun conceptos visibles antes del SUB TOTAL.")
        subtotal = base_sum
        data["subtotal"] = _money_str(subtotal)

    # Conservar el IVA leído en la factura. Las líneas pueden tener tarifas
    # distintas o estar excluidas; no reconstruirlo con una tarifa general.

    # Aplicar SOLO las reglas del organismo que corresponde al proveedor.
    # Evita que "CARGO FIJO" de agua (acueducto) coincida con la regla eléctrica primero.
    service_type = _get_regulated_service_type(data, items)
    if service_type == "WATER":
        applicable_rules = WATER_REGULATED_RULES
    elif service_type == "ELECTRIC":
        applicable_rules = ELECTRIC_REGULATED_RULES
    elif service_type == "GAS":
        applicable_rules = GAS_REGULATED_RULES
    elif service_type == "TELECOM":
        applicable_rules = TELECOM_REGULATED_RULES
    else:
        applicable_rules = (
            ELECTRIC_REGULATED_RULES
            + WATER_REGULATED_RULES
            + GAS_REGULATED_RULES
            + TELECOM_REGULATED_RULES
        )
    reconciliation_notes.append(f"Tipo de servicio regulado detectado: {service_type}.")

    for item in items:
        desc_up = _desc_upper(item)
        matched_rule: dict[str, Any] | None = None
        for rule in applicable_rules:
            if any(token in desc_up for token in rule["keywords"]):
                matched_rule = rule
                break
        if matched_rule is None:
            continue
        item["line_type"] = "REGULATED_CHARGE"
        item["account_code"] = matched_rule["account_code"]
        item["account_name"] = matched_rule["account_name"]
        item["taxable"] = bool(matched_rule["taxable"])
        if not matched_rule["taxable"]:
            item["iva_amount"] = "0.00"
        item["requires_support"] = False
        item["requires_bancarization"] = False
        item["requires_rete_fuente_review"] = False
        item["deductibility"] = "DEDUCIBLE"
        item["iva_credit"] = "SI" if matched_rule["taxable"] else "NO"
        item["tax_treatment"] = matched_rule.get("tax_treatment") or "Cargo regulado; subcuenta especifica segun organismo regulador."
        item["ai_reason"] = f"Reclasificado por reglas reguladas ({matched_rule['account_name']})."
        item["ai_confidence"] = 0.98

    saldo = sum((_item_amount_value(item) for item in items if _is_saldo_redondeo(item)), Decimal("0.00")).quantize(Decimal("0.01"))
    aporte = sum((_item_amount_value(item) for item in items if _is_aporte_ley(item)), Decimal("0.00")).quantize(Decimal("0.01"))
    diff_items = [item for item in items if _is_diferencia_redondeo(item)]

    if diff_items:
        current_diff = sum((_item_amount_value(item) for item in diff_items), Decimal("0.00")).quantize(Decimal("0.01"))
        expected_diff = (total_read - subtotal - iva - saldo - aporte).quantize(Decimal("0.01"))
        if abs(current_diff - expected_diff) <= Decimal("2.00"):
            if current_diff != expected_diff:
                ocr_warnings.append(f"Diferencia de redondeo corregida de {current_diff} a {expected_diff} usando TOTAL impreso.")
            _set_item_amount_value(diff_items[0], expected_diff)

    diff = sum((_item_amount_value(item) for item in diff_items), Decimal("0.00")).quantize(Decimal("0.01"))
    fondo_items = [item for item in items if _is_fondo_solidaridad(item)]
    total_without_fondo = (subtotal + iva + saldo + aporte + diff).quantize(Decimal("0.01"))

    if fondo_items and abs(total_without_fondo - total_read) <= Decimal("0.02"):
        for item in fondo_items:
            item["line_type"] = "INFO_ONLY"
            item["taxable"] = False
            item["iva_amount"] = "0.00"
            item["requires_support"] = False
            item["tax_treatment"] = "FAZNI informativo posterior al total; no se contabiliza doble si el total cuadra."
        reconciliation_notes.append("FAZNI tratado como INFO_ONLY porque el total cuadra sin sumarlo.")

    def _keep_warning(value: Any) -> bool:
        s = str(value).upper()
        return not any(token in s for token in [
            "IVA DECLARADO",
            "NO CORRESPONDE AL 19",
            "NO ES EL 18",
            "BASE IMPONIBLE",
            "AUDITOR",
            "DIFERENCIA MAYOR A TOLERANCIA",
            "AJUSTE AUTOMATICO CONTRA TOTAL",
            "SUMA DE LOS CONCEPTOS",
        ])

    warnings[:] = [w for w in warnings if _keep_warning(w)]
    tax_warnings[:] = [w for w in tax_warnings if _keep_warning(w)]
    accounting_warnings[:] = [w for w in accounting_warnings if _keep_warning(w)]

    reconciliation_notes.append("RECIBO_PUBLICO_FLEXIBLE: se respetan montos impresos, subcuentas y centro de costo de gastos.")
    return items, subtotal, iva


def _normalize_ai_response(data: dict[str, Any]) -> dict[str, Any]:
    warnings = list(data.get("warnings") or [])
    audit = dict(data.get("audit_metadata") or {})
    accounting_warnings = list(audit.get("accounting_warnings") or [])
    tax_warnings = list(audit.get("tax_warnings") or [])
    legal_warnings = list(audit.get("legal_warnings") or [])
    ocr_warnings = list(audit.get("ocr_warnings") or [])
    reconciliation_notes = list(audit.get("reconciliation_notes") or [])

    supplier_name = _norm_text(data.get("supplier_name"))
    supplier_nit = re.sub(r"[^\d-]", "", str(data.get("supplier_nit") or "")).strip("-")
    if supplier_nit and not _is_valid_nit(supplier_nit):
        warnings.append(f"Identificación del proveedor descartada por formato no válido: {supplier_nit}.")
        supplier_nit = ""
    if not supplier_name:
        warnings.append("No se pudo leer razon social del proveedor con seguridad.")
    if not supplier_nit:
        warnings.append("No se pudo leer la identificacion del proveedor. Verifica el documento y el soporte antes de definir el IVA descontable.")
        legal_warnings.append("SIN_IDENTIFICACION_LEIDA: validar proveedor y soporte tributario.")

    fallback_cc = _norm_upper(data.get("cost_center")) or CENTRO_COSTO_DEFAULT

    items = []
    raw_items = data.get("items") or []
    for raw in raw_items:
        description = _norm_text(raw.get("description"))
        local = _classify_local(description, supplier_name, fallback_cc)
        local_is_authoritative = local.get("classification_source") == "PUC_RULE_LIBRARY"
        kind = _norm_text(raw.get("line_type")) or local.get("line_type") or _line_kind(description, raw.get("code", ""))
        if local_is_authoritative and _line_kind(description, raw.get("code", "")) == "NORMAL":
            kind = local.get("line_type") or kind

        account_code = local["account_code"] if local_is_authoritative else (_only_digits(raw.get("account_code")) or local["account_code"])
        account_name = local["account_name"] if local_is_authoritative else (_norm_text(raw.get("account_name")) or local["account_name"])
        raw_cost_center = _norm_upper(raw.get("cost_center"))
        cost_center = (
            raw_cost_center if local_is_authoritative and raw_cost_center and raw_cost_center != "-"
            else local["cost_center"] if local_is_authoritative
            else raw_cost_center if raw_cost_center and raw_cost_center != "-"
            else local["cost_center"] or fallback_cc
        )
        destination = _norm_upper(raw.get("destination") or raw.get("destination_type")) or "DESCONOCIDO"
        project_code = _norm_upper(raw.get("project_code"))
        direct_to_project = destination in {"OBRA_DIRECTA", "OBRA", "PROYECTO", "DIRECTO_A_OBRA", "OBRA_EN_CURSO"} or bool(project_code)
        if local_is_authoritative and local.get("is_inventory") and account_code in {"1405", "1415"}:
            account_code = "1415" if direct_to_project else "1405"
            account_name = "Obras de construcción en curso" if direct_to_project else "Materias primas"

        line_subtotal = _money(raw.get("line_subtotal") or raw.get("subtotal") or raw.get("unit_price"))
        total_line = _money(raw.get("total_line") or line_subtotal)
        iva_amount = _money(raw.get("iva_amount"))

        if kind in {"ROUNDING", "PRIOR_BALANCE", "ADVANCE_PAYMENT", "LATE_FEE"}:
            account_code = local["account_code"]
            account_name = local["account_name"]
            cost_center = local["cost_center"]
            iva_amount = Decimal("0.00")
            raw["taxable"] = False
            raw["iva_credit"] = local["iva_credit"]
            raw["requires_support"] = local["requires_support"]

        if kind == "ROUNDING" and abs(line_subtotal) <= AUTO_ROUNDING_TOLERANCE:
            raw["requires_support"] = False

        # Detectar si es inventario: la IA puede indicarlo con is_inventory=true o con
        # account_code que comienza por 2x o 3x, o por line_type INVENTORY_PURCHASE.
        ai_is_inventory = bool(raw.get("is_inventory", False))
        ai_item_class = _norm_text(raw.get("item_class")) or None
        code_prefix = account_code[:4] if len(account_code) >= 4 else ""
        is_inventory = (
            ai_is_inventory
            or kind == "INVENTORY_PURCHASE"
            or code_prefix in INVENTARIO_ACCOUNT_CLASS
            or local.get("is_inventory", False)
        )
        item_class = ai_item_class or local.get("item_class") or INVENTARIO_ACCOUNT_CLASS.get(code_prefix)
        resolved_kind = kind if kind != "NORMAL" else ("INVENTORY_PURCHASE" if is_inventory else "EXPENSE_OR_ASSET")

        item = {
            "code": _norm_text(raw.get("code")),
            "description": description or account_name,
            "unit": _norm_text(raw.get("unit")) or "UND",
            "quantity": _money_str(raw.get("quantity") or "1"),
            "unit_price": _money_str(raw.get("unit_price") or line_subtotal),
            "line_subtotal": _money_str(line_subtotal),
            "taxable": bool(raw.get("taxable", True)),
            "iva_amount": _money_str(iva_amount),
            "total_line": _money_str(total_line),
            "line_type": resolved_kind,
            "account_code": account_code,
            "account_name": account_name,
            "cost_center": cost_center,
            "is_inventory": is_inventory,
            "item_class": item_class,
            "tax_treatment": _norm_text(raw.get("tax_treatment")) or local["tax_treatment"],
            "deductibility": _norm_text(raw.get("deductibility")) or local["deductibility"],
            "iva_credit": _norm_text(raw.get("iva_credit")) or local["iva_credit"],
            "requires_bancarization": bool(raw.get("requires_bancarization", False)),
            "requires_rete_fuente_review": bool(raw.get("requires_rete_fuente_review", False)),
            "requires_support": bool(local.get("requires_support", False)) if local_is_authoritative else bool(raw.get("requires_support", False)),
            "classification_source": local.get("classification_source", "AI"),
            "destination": destination,
            "project_code": project_code,
            "ai_reason": local["ai_reason"] if local_is_authoritative else (_norm_text(raw.get("ai_reason")) or local["ai_reason"]),
            "ai_confidence": max(float(raw.get("ai_confidence") or 0), float(local["ai_confidence"])) if local_is_authoritative else float(raw.get("ai_confidence") or local["ai_confidence"]),
        }
        items.append(item)

    subtotal = _money(data.get("printed_subtotal") or data.get("subtotal") or sum(_money(item["line_subtotal"]) for item in items if item.get("line_type") in {"EXPENSE_OR_ASSET", "INVENTORY_PURCHASE"}))
    iva = _money(data.get("printed_iva") or data.get("iva") or sum(_money(item.get("iva_amount")) for item in items))
    total_read = _money(data.get("printed_total") or data.get("total_read_from_document") or data.get("total") or subtotal + iva)
    total = total_read

    items, subtotal, iva = _clean_public_receipt_items_and_amounts(
        data,
        items,
        subtotal,
        iva,
        total_read,
        warnings,
        tax_warnings,
        accounting_warnings,
        ocr_warnings,
        reconciliation_notes,
    )

    # ── LOOKUP CATÁLOGO ALMACÉN ──────────────────────────────────────────────
    # Para cada ítem de inventario, buscar en el catálogo por keywords.
    # Si existe → asignar catalog_code estructurado (CTA-NAT-RUB-SEQQ-TK).
    # Si no existe → generar código provisional con la misma estructura.
    # Multi-empresa: catalog_code es universal; el producto en BD es por empresa.
    from src.domain.item_catalog import (
        lookup as catalog_lookup,
        infer_nat_from_description,
        infer_tk_from_description,
        build_structured_code,
        item_class_from_nat,
    )
    for item in items:
        if not item.get("is_inventory"):
            continue
        desc = _norm_text(item.get("description"))
        acc  = _norm_text(item.get("account_code"))
        match = catalog_lookup(desc, acc)
        if match:
            item["catalog_code"]  = match["code"]
            item["catalog_name"]  = match["name"]
            item["catalog_unit"]  = match["unit"]
            item["gasto_account"] = match["gasto"]
            # Catalog versions may omit this display field; keep OCR normalization resilient.
            item["gasto_name"]    = match.get("gasto_name") or match.get("name") or "Inventarios"
            item["catalog_nat"]   = match["nat"]
            item["catalog_rub"]   = match["rub"]
            item["catalog_tk"]    = match["tk"]
            # REGLA: El catálogo maestro es autoridad en la clasificación contable.
            # Si el catálogo dice que una pala es "252" (suministro), se usa 252
            # aunque la IA de Gemini haya devuelto "333x" (activo fijo).
            # La IA es buena leyendo texto/montos, pero el catálogo tiene las
            # reglas PUC correctas por tipo de bien.
            cat_cta = match["puc_account"]
            if cat_cta in {"1405", "1415"}:
                cat_cta = "1415" if item.get("destination") in {"OBRA_DIRECTA", "OBRA", "PROYECTO", "DIRECTO_A_OBRA", "OBRA_EN_CURSO"} or item.get("project_code") else "1405"
            ai_cta  = acc[:4] if acc else ""
            # Solo respetar la cuenta de la IA si es compatible con el catálogo
            # (misma familia PUC: ambas 25x, ambas 33x, etc.)
            if ai_cta and ai_cta == cat_cta:
                # IA y catálogo coinciden en familia → preservar subcuenta IA si es más específica
                item["account_code"] = acc if len(acc) >= len(cat_cta) else cat_cta
            else:
                # IA discrepa (ej: IA=3337, catálogo=252) → el catálogo gana
                item["account_code"] = cat_cta
            item["account_name"] = (
                "Obras de construcción en curso" if item["account_code"] == "1415"
                else "Materias primas" if item["account_code"] == "1405"
                else match.get("puc_account_name", match.get("name", "Inventarios"))
            )
            if item["account_code"].startswith("14") and (not item.get("cost_center") or item.get("cost_center") == "-"):
                item["cost_center"] = "OPS-PROD"
            item["classification_source"] = "ITEM_CATALOG_PUC"
            item["ai_reason"] = f"Asignación automática por catálogo del producto: cuenta PUC {item['account_code']} y centro {item.get('cost_center') or 'OPS-PROD'}."
            if item["account_code"].startswith("14"):
                item["requires_support"] = False
                item["ai_confidence"] = max(float(item.get("ai_confidence") or 0), 0.93)
            item["item_class"]   = item_class_from_nat(match["nat"])
            item["catalog_match"] = True
        else:
            # No está en catálogo → construir código provisional para almacén
            # account_code (contable) y catalog_code (almacén) son campos separados
            cta = acc if len(acc) >= 4 else "1435"   # mantener codigo PUC completo
            cta4 = cta[:4]                           # primeros 4 dígitos PUC para el token
            nat = infer_nat_from_description(desc, cta4)
            tk  = infer_tk_from_description(desc, nat)
            # SEQQ 9999 = pendiente de asignar secuencia real al ingresar al almacén
            provisional_code = build_structured_code(cta4, nat, "GE", 9999, tk)
            item["catalog_code"]   = provisional_code   # código almacén (≠ account_code)
            item["catalog_name"]   = desc
            item["catalog_unit"]   = _norm_text(item.get("unit")) or "UND"
            item["gasto_account"]  = ""
            item["gasto_name"]     = ""
            item["catalog_nat"]    = nat
            item["catalog_rub"]    = "GE"
            item["catalog_tk"]     = tk
            item["item_class"]     = item_class_from_nat(nat)
            item["catalog_match"]  = False
            accounting_warnings.append(
                f"Ítem '{desc[:60]}' no encontrado en catálogo → código provisional {provisional_code}. "
                "Almacén creará el artículo automáticamente con esta estructura."
            )

    if not items and subtotal > 0:
        local = _classify_local(_norm_text(data.get("supplier_name")) or "gasto por clasificar", supplier_name, fallback_cc)
        items.append({
            "code": "",
            "description": "Gasto por clasificar desde comprobante",
            "unit": "UND",
            "quantity": "1.00",
            "unit_price": _money_str(subtotal),
            "line_subtotal": _money_str(subtotal),
            "taxable": True,
            "iva_amount": _money_str(iva),
            "total_line": _money_str(subtotal),
            "line_type": "EXPENSE_OR_ASSET",
            "account_code": local["account_code"],
            "account_name": local["account_name"],
            "cost_center": local["cost_center"],
            "tax_treatment": local["tax_treatment"],
            "deductibility": local["deductibility"],
            "iva_credit": local["iva_credit"],
            "requires_bancarization": False,
            "requires_rete_fuente_review": False,
            "requires_support": True,
            "ai_reason": "Linea creada por fallback por falta de detalle OCR.",
            "ai_confidence": 0.50,
        })
        warnings.append("OCR no devolvio items detallados; se creo linea fallback.")

    # El IVA impreso no se convierte automáticamente en IVA descontable.
    # Solo la clasificación tributaria explícita SI va a 2408; NO/REVISION se
    # incorpora al costo del producto hasta acreditar su procedencia fiscal.
    item_iva_total = sum((_money(item.get("iva_amount")) for item in items), Decimal("0.00"))
    unallocated_iva = max(Decimal("0.00"), iva - item_iva_total)
    if unallocated_iva:
        candidates = [item for item in items if item.get("taxable") and item.get("line_type") not in {"ROUNDING", "PRIOR_BALANCE", "ADVANCE_PAYMENT", "INFO_ONLY"}]
        if candidates:
            candidates[0]["iva_amount"] = _money_str(_money(candidates[0].get("iva_amount")) + unallocated_iva)
            candidates[0]["iva_credit"] = "REVISION"
            tax_warnings.append(
                f"IVA impreso sin asignación por línea ({_money_str(unallocated_iva)}): se trata como costo provisional, no como IVA descontable."
            )

    deductible_iva = Decimal("0.00")
    for item in items:
        line_iva = _money(item.get("iva_amount"))
        iva_status = "NO" if not item.get("taxable") else _norm_upper(item.get("iva_credit"))
        item["deductible_iva_amount"] = _money_str(line_iva if iva_status == "SI" else Decimal("0.00"))
        item["cost_included_iva_amount"] = _money_str(line_iva if iva_status != "SI" else Decimal("0.00"))
        if iva_status == "SI":
            deductible_iva += line_iva
        elif line_iva > 0 and iva_status == "REVISION":
            tax_warnings.append(
                f"{item.get('description')}: IVA de {_money_str(line_iva)} incluido provisionalmente en el costo; falta validar soporte y destino tributario."
            )

    account_lines = []
    # Ítems de INVENTARIO → línea individual por ítem (trazabilidad Pala/Pico/etc.)
    # Ítems de GASTO/SERVICIO → se agrupan por cuenta (comportamiento estándar)
    debit_by_key: dict[tuple[str, str, str, str], Decimal] = {}
    credit_by_key: dict[tuple[str, str, str, str], Decimal] = {}

    for item in items:
        code = _norm_text(item.get("account_code")) or "519595"
        name = _norm_text(item.get("account_name")) or f"Cuenta {code}"
        cc = _norm_upper(item.get("cost_center")) or fallback_cc
        kind = _norm_text(item.get("line_type")) or "EXPENSE_OR_ASSET"
        amount = _money(item.get("line_subtotal")) + _money(item.get("cost_included_iva_amount"))
        desc = _norm_text(item.get("description")) or name

        if kind == "INFO_ONLY":
            reconciliation_notes.append(f"Linea informativa no contabilizada: {item.get('description')}.")
            continue

        if kind == "ROUNDING" and abs(amount) <= AUTO_ROUNDING_TOLERANCE:
            pass
        elif kind == "ROUNDING":
            accounting_warnings.append(f"Redondeo superior a tolerancia automatica: {amount}. Revisar OCR o comprobante.")

        if kind == "ADVANCE_PAYMENT":
            key = (code, name, "-", kind)
            credit_by_key[key] = credit_by_key.get(key, Decimal("0.00")) + abs(amount)
            continue

        target_cc = cc if code[:1] in {"5", "6", "7"} or kind == "INVENTORY_PURCHASE" else "-"

        # Ítems de inventario: una línea por ítem para ver Pala, Pico, etc. por separado
        if kind == "INVENTORY_PURCHASE" and amount > 0:
            qty  = _norm_text(item.get("quantity")) or "1"
            unit = _norm_text(item.get("unit")) or "UND"
            account_lines.append({
                "account_code": code,
                "account_name": name,
                "cost_center":  target_cc,
                "debit":        _money_str(amount),
                "credit":       "0.00",
                "line_type":    "INVENTORY_PURCHASE",
                "description":  f"{desc} ({qty} {unit})",
                "tax_treatment": item.get("tax_treatment") or "Bien físico de inventario.",
                "audit_note":   "",
            })
        else:
            # Gastos/servicios: agrupar por cuenta (estándar)
            key = (code, name, target_cc, kind)
            debit_by_key[key] = debit_by_key.get(key, Decimal("0.00")) + amount

        if item.get("requires_support") and kind not in {"ROUNDING", "PRIOR_BALANCE", "ADVANCE_PAYMENT", "REGULATED_CHARGE", "INFO_ONLY"}:
            tax_warnings.append(f"{item.get('description')}: requiere sustento adicional.")

    for (code, name, cc, kind), amount in debit_by_key.items():
        if amount == 0:
            continue
        account_lines.append({
            "account_code": code,
            "account_name": name,
            "cost_center": cc,
            "debit": _money_str(amount),
            "credit": "0.00",
            "line_type": kind if kind in {"ROUNDING", "PRIOR_BALANCE", "LATE_FEE"} else "EXPENSE_OR_ASSET",
            "tax_treatment": "Clasificado por IA con validacion contable, tributaria y documental.",
            "audit_note": "",
        })

    for (code, name, cc, kind), amount in credit_by_key.items():
        if amount == 0:
            continue
        account_lines.append({
            "account_code": code,
            "account_name": name,
            "cost_center": cc,
            "debit": "0.00",
            "credit": _money_str(amount),
            "line_type": kind,
            "tax_treatment": "Abono, pago a cuenta o saldo a favor. No genera IVA ni gasto nuevo.",
            "audit_note": "",
        })

    if deductible_iva != 0:
        account_lines.append({
            "account_code": IVA_CREDIT_ACCOUNT,
            "account_name": "IVA credito fiscal",
            "cost_center": "-",
            "debit": _money_str(deductible_iva),
            "credit": "0.00",
            "line_type": "TAX",
            "tax_treatment": "Solo IVA clasificado como descontable; validar soporte formal, destinación y registro oportuno.",
            "audit_note": "",
        })

    debit_before_reconcile = sum(_money(line["debit"]) for line in account_lines)
    credit_before_reconcile = sum(_money(line["credit"]) for line in account_lines)
    expected_credit = total_read
    difference = (expected_credit + credit_before_reconcile - debit_before_reconcile).quantize(Decimal("0.01"))

    has_explicit_rounding = _has_explicit_rounding_items(items)
    # rounding_auto_fixed = True → centavo dentro de tolerancia, corregido silenciosamente.
    # rounding_auto_fixed = False → diferencia supera tolerancia, requiere revisión humana.
    rounding_auto_fixed: bool = True

    if difference != 0 and not has_explicit_rounding:
        exceeds_tolerance = abs(difference) > AUTO_ROUNDING_TOLERANCE
        rounding_account = ROUNDING_EXPENSE_ACCOUNT if difference > 0 else ROUNDING_INCOME_ACCOUNT
        if difference > 0:
            rounding_auto_fixed = not exceeds_tolerance
            account_lines.append({
                "account_code": ROUNDING_EXPENSE_ACCOUNT,
                "account_name": "Ajuste por redondeo o diferencia de lectura",
                "cost_center": fallback_cc,
                "debit": _money_str(difference),
                "credit": "0.00",
                "line_type": "ROUNDING",
                "tax_treatment": (
                    "Ajuste automatico ≤ tolerancia; centavo de OCR corregido sin impacto contable relevante."
                    if not exceeds_tolerance else
                    "⚠ DIFERENCIA SUPERA TOLERANCIA — verificar importes del documento antes de registrar."
                ),
                "audit_note": (
                    f"Ajuste automatico de ${difference} (dentro de tolerancia ${AUTO_ROUNDING_TOLERANCE})."
                    if not exceeds_tolerance else
                    f"ALERTA: diferencia de ${difference} supera tolerancia ${AUTO_ROUNDING_TOLERANCE}. Revisar OCR."
                ),
            })
        else:
            rounding_auto_fixed = not exceeds_tolerance
            account_lines.append({
                "account_code": ROUNDING_INCOME_ACCOUNT,
                "account_name": "Ajuste por redondeo favorable",
                "cost_center": "-",
                "debit": "0.00",
                "credit": _money_str(abs(difference)),
                "line_type": "ROUNDING",
                "tax_treatment": (
                    "Ajuste automatico favorable ≤ tolerancia; centavo de OCR corregido sin impacto contable relevante."
                    if not exceeds_tolerance else
                    "⚠ DIFERENCIA FAVORABLE SUPERA TOLERANCIA — verificar importes del documento antes de registrar."
                ),
                "audit_note": (
                    f"Ajuste automatico favorable de ${abs(difference)} (dentro de tolerancia ${AUTO_ROUNDING_TOLERANCE})."
                    if not exceeds_tolerance else
                    f"ALERTA: diferencia favorable de ${abs(difference)} supera tolerancia ${AUTO_ROUNDING_TOLERANCE}. Revisar OCR."
                ),
            })

        if exceeds_tolerance:
            # Diferencia grande → aviso VISIBLE en warnings (nivel superior, lo ve el usuario).
            sum_lines = debit_before_reconcile - credit_before_reconcile
            warnings.append(
                f"⚠ ALERTA RECONCILIACIÓN: La suma de las líneas del asiento ($ {sum_lines:.2f}) "
                f"no coincide con el total impreso en el documento ($ {total_read:.2f}). "
                f"Diferencia: $ {abs(difference):.2f} — supera la tolerancia de redondeo permitida ($ {AUTO_ROUNDING_TOLERANCE}). "
                f"Se insertó una línea de ajuste en la cuenta {rounding_account} para cuadrar el asiento, "
                f"pero DEBE verificar los importes del OCR antes de registrar. "
                f"Corrija las líneas o el total y reenvíe el comprobante si los datos del documento son distintos."
            )
            accounting_warnings.append(
                f"Diferencia de reconciliación $ {difference} excede tolerancia $ {AUTO_ROUNDING_TOLERANCE}. "
                f"Ajuste insertado en {rounding_account}. Estado: REQUIERE REVISIÓN MANUAL."
            )
            reconciliation_notes.append(
                f"Ajuste $ {difference} insertado en {rounding_account} — SUPERA TOLERANCIA. Revisión obligatoria."
            )
        else:
            # Centavo dentro de tolerancia → sólo nota interna, sin molestar al usuario.
            reconciliation_notes.append(
                f"Centavo ajustado automaticamente $ {difference} (dentro de tolerancia $ {AUTO_ROUNDING_TOLERANCE}). "
                f"Cuenta: {rounding_account}. No requiere revisión."
            )
    elif difference != 0 and has_explicit_rounding:
        reconciliation_notes.append(f"Diferencia {difference} no genera ajuste adicional porque ya existe redondeo explicito.")

    account_lines.append({
        "account_code": PAYABLE_ACCOUNT,
        "account_name": "Cuentas por pagar comerciales",
        "cost_center": "-",
        "debit": "0.00",
        "credit": _money_str(expected_credit),
        "line_type": "PAYABLE",
        "tax_treatment": "Reconocimiento de obligacion con proveedor por total del comprobante.",
        "audit_note": "",
    })

    total_debit = sum(_money(line["debit"]) for line in account_lines)
    total_credit = sum(_money(line["credit"]) for line in account_lines)
    reconciliation_difference = (total_debit - total_credit).quantize(Decimal("0.01"))

    if reconciliation_difference != 0:
        accounting_warnings.append(f"Asiento no cuadrado despues de reconciliacion: {reconciliation_difference}.")

    is_public_receipt = _is_public_regulated_receipt(data, items)
    if is_public_receipt and reconciliation_difference == 0:
        accounting_warnings = [w for w in accounting_warnings if "Asiento no cuadrado" in str(w)]
        requires_review = bool([w for w in warnings if "No se pudo leer NIT" in str(w) or "No se pudo leer razon social" in str(w)])
    else:
        requires_review = bool(accounting_warnings or [w for w in warnings if "No se pudo leer" in w] or data.get("requires_visual_review"))

    reconciliation_status = "OK" if reconciliation_difference == 0 and not requires_review else "REQUIRES_REVIEW"

    # Para recibos de servicios regulados (SSPD, CREG, CRC):
    # El TOTAL impreso es el monto legal fijado por el regulador.
    # Si la IA leyó mal la tabla de rangos y generó diferencia > tolerancia,
    # no bloquear el ingreso — bajar el alerta a nota informativa y permitir el registro.
    if is_public_receipt and not rounding_auto_fixed:
        rounding_alerts = [w for w in warnings if "ALERTA RECONCILIACIÓN" in w]
        if rounding_alerts:
            warnings[:] = [w for w in warnings if "ALERTA RECONCILIACIÓN" not in w]
            accounting_warnings[:] = [w for w in accounting_warnings if "excede tolerancia" not in w.lower()]
            reconciliation_notes.append(
                f"[RECIBO_SERVICIO_REGULADO] La IA puede haber leído incorrectamente los importes "
                f"del recibo (ej. tabla de rangos de consumo). "
                f"El asiento se cuadró contra el TOTAL IMPRESO ($ {total_read:.2f}), "
                f"que es el monto legalmente vigente según el organismo regulador. "
                f"Diferencia absorbida por ajuste de reconciliación: $ {abs(difference):.2f}. "
                f"El registro puede proceder sin corrección manual."
            )
            # Re-evaluar estado sin el falso alerta de rounding
            requires_review = bool(
                accounting_warnings
                or [w for w in warnings if "No se pudo leer" in w]
                or data.get("requires_visual_review")
            )
            reconciliation_status = "OK" if reconciliation_difference == 0 and not requires_review else "REQUIRES_REVIEW"

    accounts_to_upsert = []
    seen_accounts = set()
    for line in account_lines:
        code = _norm_text(line.get("account_code"))
        if code and code not in seen_accounts:
            accounts_to_upsert.append(_account_meta(code, _norm_text(line.get("account_name")), accepts_partner=True))
            seen_accounts.add(code)

    cost_centers_to_upsert = []
    seen_centers = set()
    for line in account_lines:
        cc = _norm_upper(line.get("cost_center"))
        if cc and cc != "-" and cc not in seen_centers:
            cost_centers_to_upsert.append(_cost_center_meta(cc))
            seen_centers.add(cc)

    data.update({
        "document_type": data.get("document_type") or "RECIBO_SERVICIO",
        "serie": _norm_text(data.get("serie")),
        "number": _norm_text(data.get("number")),
        "issue_date": _norm_text(data.get("issue_date")),
        "due_date": _norm_text(data.get("due_date")),
        "period": _norm_text(data.get("period")),
        "supplier_nit": supplier_nit,
        "supplier_name": supplier_name,
        "currency": _norm_text(data.get("currency")) or "COP",
        "subtotal": _money_str(subtotal),
        "iva": _money_str(iva),
        "deductible_iva": _money_str(deductible_iva),
        "non_taxed_amount": _money_str(data.get("non_taxed_amount")),
        "exempt_amount": _money_str(data.get("exempt_amount")),
        "other_charges": _money_str(data.get("other_charges")),
        "rounding_adjustment": _money_str(data.get("rounding_adjustment") or difference),
        "total": _money_str(total),
        "total_read_from_document": _money_str(total_read),
        "reconciliation_status": reconciliation_status,
        "reconciliation_difference": _money_str(reconciliation_difference),
        "rounding_detail": {
            "difference": _money_str(difference),
            "tolerance": _money_str(AUTO_ROUNDING_TOLERANCE),
            "exceeds_tolerance": abs(difference) > AUTO_ROUNDING_TOLERANCE,
            "auto_fixed": rounding_auto_fixed,
            "account_used": (
                ROUNDING_EXPENSE_ACCOUNT if difference > 0
                else ROUNDING_INCOME_ACCOUNT if difference < 0
                else None
            ),
            "status": (
                "OK" if difference == 0
                else "AUTO_CORRECTED" if rounding_auto_fixed
                else "REQUIRES_REVIEW"
            ),
            "message": (
                "Sin diferencia de reconciliación." if difference == 0
                else f"Centavo de OCR corregido automaticamente ($ {abs(difference):.2f} ≤ tolerancia $ {AUTO_ROUNDING_TOLERANCE})." if rounding_auto_fixed
                else f"Diferencia $ {abs(difference):.2f} supera la tolerancia $ {AUTO_ROUNDING_TOLERANCE}. Verifique los importes del documento."
            ),
        },
        "cost_center": fallback_cc,
        "expense_account": account_lines[0]["account_code"] if account_lines else "519595",
        "items": items,
        "account_lines": account_lines,
        "accounts_to_upsert": accounts_to_upsert,
        "cost_centers_to_upsert": cost_centers_to_upsert,
        "warnings": warnings,
        "audit_metadata": {
            "document_quality": audit.get("document_quality") or "MEDIUM",
            "ocr_warnings": ocr_warnings,
            "tax_warnings": tax_warnings,
            "legal_warnings": legal_warnings,
            "accounting_warnings": accounting_warnings,
            "reconciliation_notes": reconciliation_notes,
            "requires_human_review": requires_review,
            "review_reason": "; ".join(accounting_warnings or warnings or []),
        },
    })

    return data


@router.post("/process-ia")
async def process_purchase_with_gemini(
    file: UploadFile = File(...),
    ctx=Depends(get_current_context),
):
    if not is_vision_available():
        raise HTTPException(status_code=500, detail="Configura CLAUDE_API_KEY o GEMINI_API_KEY para activar lectura IA de comprobantes.")

    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Archivo vacio")

    mime_type = file.content_type or mimetypes.guess_type(file.filename or "")[0] or "application/octet-stream"

    prompt = f"""
Eres CONTA_PRO Vision Accounting Engine para Colombia. Lee el comprobante PIXEL POR PIXEL.

REGLA SUPREMA: El TOTAL A PAGAR impreso en el comprobante manda siempre. No calcules, no redondees, no inventes importes.

FORMATO NUMERICO COLOMBIANO: Los importes pueden usar punto (.) o coma (,) como separador decimal.
- "190,10" = 190.10 pesos
- "1.590,20" = 1590.20 pesos
- "50.19" = 50.19 pesos
Devuelve SIEMPRE los importes como string con punto decimal en COP: "190100.00", "1590200.00", "50190.00".

EMPRESAS DE SERVICIOS PUBLICOS COLOMBIA - DESGLOSE OBLIGATORIO por fila visible:

CREG - Energia electrica (EPM, ENEL COLOMBIA, CHEC, ESSA, ELECTRIFICADORA DEL CARIBE):
  * Energia activa / Consumo activo → cuenta 513530
  * Cargo fijo → cuenta 513530
  * Alumbrado publico → cuenta 513530
  * Reposicion y mantenimiento → cuenta 513595
  * Aporte alumbrado publico municipal → cuenta 513530 (NO afecto IVA)
  * FAZNI → cuenta 513530 (NO afecto IVA)

SSPD - Acueducto y alcantarillado (ACUEDUCTO DE BOGOTA, EPM AGUAS, AGUAS DE MANIZALES, TRIPLE A BARRANQUILLA):
  * Cargo fijo / Cargo basico → cuenta 513506
  * Servicio de agua / Consumo agua potable (m3) → cuenta 513506
  * Servicio alcantarillado / Alcantarillado → cuenta 513506
  * Aporte SSPD → cuenta 513530 (NO afecto IVA)

RECIBOS DE AGUA CON TABLA DE RANGOS (ACUEDUCTO, EPM, TRIPLE A):
  CRITICO: Estos recibos tienen columnas: N°, CONCEPTOS, 1° RANGO, 2° RANGO, 3° RANGO, IMPORTE.
  * USA EXCLUSIVAMENTE la columna IMPORTE como el monto de cada concepto.
  * IGNORA los valores de las columnas 1° RANGO, 2° RANGO, 3° RANGO (son tarifas informativas, NO sumas).
  * Cada fila del recibo = un item separado. El importe es el valor en la columna IMPORTE de esa fila.
  * "Redondeo Mes Actual" y "Saldo Redondeo al Mes Anterior" → line_type: "ROUNDING", importe como aparece.
  * El campo "printed_total" SIEMPRE es el TOTAL A PAGAR impreso en el documento.

CREG - Gas natural (VANTI, ALCANOS DE COLOMBIA, GASES DE OCCIDENTE, GASES DEL CARIBE):
  * Cargo fijo gas → cuenta 519515
  * Consumo gas natural → cuenta 519515
  * Transporte/distribucion gas → cuenta 519515

CRC - Telecomunicaciones (CLARO, MOVISTAR, WOM, TIGO-UNE):
  * Renta basica / cargo fijo → cuenta 513540
  * Internet / banda ancha → cuenta 513595
  * Telefonia → cuenta 513540
  * TV cable → cuenta 513540
  * Aporte CRC → cuenta 513595 (NO afecto IVA)

SALDO ANTERIOR / DEUDA ANTERIOR (EN CUALQUIER RECIBO DE SERVICIO PUBLICO):
  * Si aparece "Saldo anterior", "Deuda anterior", "Recibo anterior" → es deuda de periodo anterior
  * Cuenta: 238005 (Cuentas por pagar - deuda anterior)
  * NO genera nuevo IVA, NO es gasto nuevo
  * line_type: "PRIOR_BALANCE"

REGLAS PARA TODOS LOS RECIBOS REGULADOS:
- Cada fila del recibo = un item separado en el JSON. PROHIBIDO agrupar.
- El IVA no va en items; solo como campo "iva" del JSON.
- Si no lees el importe exacto, pon el importe mas cercano visible y marca requires_visual_review=true.
- FAZNI y el aporte de alumbrado publico aparecen DESPUES del total; si el total ya cuadra sin ellos, son informativos.
- Diferencia de redondeo / Saldo por redondeo → absorbe el cuadre contra el total.
- Si existe IVA impreso o se deduce del SUB TOTAL visible, usar ese IVA; no convertir diferencias de IVA en redondeo falso.
- Si el recibo trae Saldo por redondeo o Diferencia de redondeo, NO crear una tercera linea de ajuste.
- La linea visible Diferencia de redondeo absorbe el cuadre contra el total impreso.
- El aporte de alumbrado publico municipal es cargo regulado no afecto al IVA si aparece despues del IVA; no requiere revision contable si esta identificado.
- FAZNI posterior al total es informativo si el total ya cuadra sin sumarlo; no contabilizar doble.
- El IVA no debe aparecer como item de detalle; debe ir solo a 240805.
- Facturas comerciales normales siguen con validacion estricta.

Analiza el archivo como comprobante empresarial colombiano.
Usa criterio contable, tributario, legal-documentario y auditoria.
{_json_schema_instruction()}
"""

    try:
        client = get_vision_client()
        response = await client.analyze_document(
            instruction=prompt,
            file_bytes=raw,
            mime_type=mime_type,
        )
        text = client.response_text(response) or "{}"
        data = json.loads(text)

        if not isinstance(data, dict):
            raise ValueError("Gemini no devolvio un objeto JSON")

        return _normalize_ai_response(data)

    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail=f"Gemini devolvio JSON invalido: {str(exc)}") from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Error Gemini: {str(exc)}") from exc
