"""Cuarta pasada: correcciones semanticas profundas Peru -> Colombia.

- Motor de nomina TS: afp -> pension
- Compras: reguladoras/empresas de servicios publicos peruanas -> colombianas
- Catalogo de almacen: codigos PCGE (20x/24x/25x/33x) -> PUC (14xx/15xx)
- HR: dni -> documento_identidad, D.L. 728 -> CST
- Planillas: tazas_afp -> tasas_pension
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ["src", "frontend/src", "scripts", "tests", "alembic", "migrations"]
EXTS = {".py", ".ts", ".tsx", ".js", ".json", ".sql"}
EXCLUDE = re.compile(r"node_modules|backups|backup_|_nuevo_temp|fix_v\d|patch_|\.bak$|dist/|build/|\.min\.|__pycache__")

# ── Nomina: AFP -> Pension (fondos RAIS) ─────────────────────────────────────
PAYROLL: list[tuple[str, str]] = [
    ("totalAfp", "totalPension"),
    ("TotalAfp", "TotalPension"),
    ("afpEmpleado", "pensionEmpleado"),
    ("afpEmpleador", "pensionEmpleador"),
    ("afp_empleado", "pension_empleado"),
    ("afp_empleador", "pension_empleador"),
    ("tazas_afp", "tasas_pension"),
    ("tasa_total_afp", "tasa_total_pension"),
    ("TazasAfp", "TasasPension"),
    ("ficha_afp_onp", "ficha_pension"),
    ("Ficha FONDO_PENSION / COLPENSIONES", "Ficha de afiliacion a fondo de pensiones"),
    ("seen_dni", "seen_cedula"),
    ("page_has_dni", "page_has_cedula"),
    ("Calculadora de remuneraciones bajo legislacion peruana (D.L. 728)", "Calculadora de nomina bajo legislacion colombiana (CST y Decreto 1639 de 2014)"),
    ("articulo 9 del D.L. 728", "articulo 23 del Codigo Sustantivo del Trabajo"),
    ("D.L. 728", "Codigo Sustantivo del Trabajo"),
]

# ── Compras: entidades y cargos regulados ────────────────────────────────────
PURCHASES: list[tuple[str, str]] = [
    ("_is_valid_ruc", "_is_valid_nit"),
    ("_is_fose_fise", "_is_fondo_solidaridad"),
    ("fose_items", "fondo_items"),
    ("total_without_fose", "total_without_fondo"),
    ('"FAZNI", "FAZNI"', '"FAZNI"'),
    ("FAZNI/FAZNI", "FAZNI"),
    ('"keywords": ("FAZNI", "FAZNI", "LEY 27510", "FONDO SOCIAL")', '"keywords": ("FAZNI", "FONDO DE SOLIDARIDAD ENERGETICA", "CONTRIBUCION DE SOLIDARIDAD")'),
    ('return "FAZNI" in desc or "FAZNI" in desc or "LEY 27510" in desc', 'return "FAZNI" in desc or "FONDO DE SOLIDARIDAD ENERGETICA" in desc'),
    ('"account_name": "Energia electrica - FAZNI/FAZNI"', '"account_name": "Energia electrica - Fondo de solidaridad energetica (FAZNI)"'),
    ('"tax_treatment": "Cargo regulado FAZNI/FAZNI no afecto al IVA."', '"tax_treatment": "Contribucion de solidaridad energetica (FAZNI); no es base gravable del IVA."'),
    ('"tax_treatment": "FAZNI/FAZNI informativo posterior al total; no se contabiliza doble si el total cuadra."', '"tax_treatment": "FAZNI informativo posterior al total; no se contabiliza doble si el total cuadra."'),
    ('reconciliation_notes.append("FAZNI/FAZNI tratado como INFO_ONLY porque el total cuadra sin sumarlo.")', 'reconciliation_notes.append("FAZNI tratado como INFO_ONLY porque el total cuadra sin sumarlo.")'),
    ('"ENEL", "LUZ DEL SUR", "SEAL", "ENOSA", "ENSA", "ENELPERU"', '"EPM", "ENEL COLOMBIA", "ACUEDUCTO DE BOGOTA", "VANTI", "GASES DEL CARIBE", "ALCANOS"'),
    ('"ENEL", "LUZ DEL SUR", "SEAL", "ENOSA", "ENSA", "ENELPERU",', '"EPM", "ENEL COLOMBIA", "ACUEDUCTO DE BOGOTA", "VANTI", "GASES DEL CARIBE", "ALCANOS",'),
    ('"MUNICIPALIDAD", "SAT", "GOBIERNO", "MINISTERIO", "ESSALUD"', '"ALCALDIA", "GOBIERNO", "MINISTERIO", "EPS", "ARL", "COLPENSIONES"'),
    ("OSINERGMIN", "CREG"),
    ("MRSE", "CARGO CONFIABILIDAD"),
    # Cuentas PCGE de servicios publicos -> PUC
    ('"account_code": "636105"', '"account_code": "513530"'),
    ("cuenta 636104", "cuenta 513595"),
    ("cuenta 636105", "cuenta 513530"),
    ("cuenta 636106", "cuenta 513530"),
    ("cuenta 636204", "cuenta 513530"),
    ("cuenta 636405", "cuenta 513595"),
    ("cuenta 421201", "cuenta 238005"),
    ("Usar 421201", "Usar 238005"),
    ("→ cuenta 636104", "→ cuenta 513595"),
    ("→ cuenta 636105", "→ cuenta 513530"),
    ("→ cuenta 636106", "→ cuenta 513530"),
    ("→ cuenta 636203", "→ cuenta 513506"),
    ("→ cuenta 636204", "→ cuenta 513530"),
    ("→ cuenta 636404", "→ cuenta 513540"),
    ("→ cuenta 636405", "→ cuenta 513595"),
    ("Cuenta: 421201", "Cuenta: 238005"),
    ("siempre 4212 ", "siempre 220505 "),
    ("usar 2522", "usar 1435"),
    ("cuenta 2522", "cuenta 1435"),
    ("van a 2522", "van a 1435"),
    ("SIEMPRE cuenta 2522", "SIEMPRE cuenta 1435"),
    ("NUNCA 3337", "NUNCA 1524"),
    ("cuenta 3337", "cuenta 1560"),
    ("esas van a 2522", "esas van a 1435"),
    ('ej: "2522"', 'ej: "1435"'),
    ('(ej: "2522", no "252")', '(ej: "1435")'),
    ("no truncar account_code completo", ""),
    ('default_cost_account=payload.account_code or "2522"', 'default_cost_account=payload.account_code or "1435"'),
    ('cta = acc if len(acc) >= 3 else "252"', 'cta = acc if len(acc) >= 4 else "1435"'),
    ("mantener subcuenta PUC completa", "mantener codigo PUC completo"),
]

# ── Catalogo de almacen: PCGE -> PUC ─────────────────────────────────────────
# Orden importa: prefijos mas largos/especificos primero
CATALOG_CTA: list[tuple[str, str]] = [
    ('"202-', '"1435-'), ('"203-', '"1435-'),
    ('"211-', '"1430-'), ('"212-', '"1430-'),
    ('"241-', '"1405-'), ('"242-', '"1405-'),
    ('"251-', '"1435-'), ('"252-', '"1435-'), ('"253-', '"1435-'),
    ('"261-', '"1435-'), ('"262-', '"1435-'),
    ('"333-', '"1516-'), ('"334-', '"1528-'),
    ('"335-', '"1524-'), ('"336-', '"1524-'), ('"337-', '"1560-'),
    ('"351-', '"1516-'), ('"352-', '"1516-'), ('"353-', '"1516-'),
    ('"201"', '"1435"'), ('"202"', '"1435"'), ('"211"', '"1430"'),
    ('"241"', '"1405"'), ('"242"', '"1405"'), ('"251"', '"1435"'),
    ('"261"', '"1435"'), ('"262"', '"1435"'),
    ('"333"', '"1516"'), ('"334"', '"1528"'), ('"335"', '"1524"'),
    ('"336"', '"1524"'), ('"337"', '"1560"'),
]

ITEM_CATALOG: list[tuple[str, str]] = [
    # NAT_TO_GASTO (PCGE 65xx/60xx/68xx -> PUC 51xx/61xx/71xx)
    ('"SU": "6561", "CO": "6562", "EP": "6564", "LI": "6569",', '"SU": "519505", "CO": "519515", "EP": "519595", "LI": "519505",'),
    ('"GA": "6569", "TI": "6561", "AG": "6569", "AL": "6569",', '"GA": "519505", "TI": "519505", "AG": "519505", "AL": "519505",'),
    ('"HM": "6569", "FE": "6569",', '"HM": "519595", "FE": "519595",'),
    ('"MP": "6021", "MC": "6021", "MF": "6021", "MM": "6022", "MA": "6031",', '"MP": "710501", "MC": "710501", "MF": "710501", "MM": "710501", "MA": "710501",'),
    ('"ME": "6012", "MD": "6012",', '"ME": "613505", "MD": "613505",'),
    ('"RM": "6531", "RE": "6531", "RN": "6531", "RI": "6531",', '"RM": "514505", "RE": "514505", "RN": "514505", "RI": "514505",'),
    ('"MQ": "6813", "EQ": "6816", "VH": "6814", "MU": "6815",', '"MQ": "516010", "EQ": "516015", "VH": "516025", "MU": "516015",'),
    ('"HT": "6817", "HE": "6817",', '"HT": "516030", "HE": "516030",'),
    ('"EX": "6562", "QU": "6569", "EC": "6411", "CB": "6412",', '"EX": "519515", "QU": "519595", "EC": "513530", "CB": "519515",'),
    # GASTO_OVERRIDES
    ('"201": "6911", "202": "6912", "211": "6111",', '"1430": "613505",'),
    ('"241": "6021", "242": "6022", "251": "6031",', '"1405": "710501",'),
    ('"261": "6411", "262": "6412",', ''),
    ('"333": "6813", "334": "6814", "335": "6815", "336": "6816", "337": "6817",', '"1516": "516010", "1528": "516025", "1524": "516015", "1560": "516030",'),
    # infer_nat_from_description colas
    ('if cta.startswith("20") or cta.startswith("21"):', 'if cta.startswith("1430") or cta.startswith("1435"):'),
    ('if cta.startswith("24"):', 'if cta.startswith("1405"):'),
    ('if cta.startswith("25"):', 'if cta.startswith("1524"): return "EQ"' + chr(10) + '    if cta.startswith("1560"): return "HT"' + chr(10) + '    if cta.startswith("1435"):'),
    ('if cta.startswith("33"):', 'if cta.startswith("1516"):'),
    ('if cta.startswith("34"):', 'if cta.startswith("1528"):'),
    ('gasto = GASTO_OVERRIDES.get(cta) or NAT_TO_GASTO.get(nat, "6569")', 'gasto = GASTO_OVERRIDES.get(cta) or NAT_TO_GASTO.get(nat, "519595")'),
]

# ── Frontend auth/workspace: ruc/dni -> nit/documento_identidad ──────────────
FRONTEND: list[tuple[str, str]] = [
    ("acNewRuc", "acNewNit"),
    ("setAcNewRuc", "setAcNewNit"),
    ("rucPersonal", "nitPersonal"),
    ("adminDni", "adminDocumentoIdentidad"),
    ("partnerRuc", "partnerNit"),
    ("companyRuc", "companyNit"),
    ("rucToTenantId", "nitToTenantId"),
    ("setNRuc", "setNNit"),
    ("const [nRuc,", "const [nNit,"),
    ("value={nRuc}", "value={nNit}"),
    ("nRuc.trim()", "nNit.trim()"),
    ("nit:nRuc.trim()", "nit:nNit.trim()"),
    ("setAcNewRuc('')", "setAcNewNit('')"),
    ("setNRuc('')", "setNNit('')"),
    ("El NIT debe tener 11 dígitos.", "Ingrese un NIT valido con digito de verificacion."),
    ('placeholder="20XXXXXXXXX" maxLength={11}', 'placeholder="900XXXXXX-X" maxLength={12}'),
    ("ph: '10XXXXXXXXX (si emite recibos)'", "ph: '900XXXXXX-X'"),
    ("número de D N I", "número de cédula"),
    ("lbl: 'CEDULA / CE *'", "lbl: 'CEDULA *'"),
    ("formatPEN(", "formatCOP("),
]


def iter_files() -> list[Path]:
    out: list[Path] = []
    for d in DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.suffix.lower() not in EXTS or not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if EXCLUDE.search(rel):
                continue
            out.append(p)
    return out


def main() -> None:
    rules_by_name = {
        "src/config/catalog.json": CATALOG_CTA,
        "src/domain/item_catalog.py": ITEM_CATALOG,
        "src/config/itemCatalog.ts": ITEM_CATALOG,
    }
    total = 0
    touched = []
    for f in iter_files():
        rel = f.relative_to(ROOT).as_posix()
        try:
            original = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        rules: list[tuple[str, str]] = []
        rules.extend(PAYROLL)
        rules.extend(PURCHASES)
        rules.extend(FRONTEND)
        rules.extend(rules_by_name.get(rel, []))
        text = original
        n = 0
        for old, new in rules:
            if old and old in text:
                n += text.count(old)
                text = text.replace(old, new)
        if n and text != original:
            f.write_text(text, encoding="utf-8")
            total += n
            touched.append((rel, n))

    touched.sort(key=lambda x: -x[1])
    print("Total correcciones: %d en %d archivos" % (total, len(touched)))
    for rel, k in touched[:40]:
        print("%5d  %s" % (k, rel))


if __name__ == "__main__":
    main()