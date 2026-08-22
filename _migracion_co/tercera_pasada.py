"""Tercera pasada: residuos embebidos en identificadores camelCase y
frases finales de tarifa 18% y Ley 28749."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ["src", "frontend/src", "scripts", "tests", "alembic", "migrations"]
EXTS = {".py", ".ts", ".tsx", ".js", ".json", ".sql"}
EXCLUDE = re.compile(r"node_modules|backups|backup_|_nuevo_temp|fix_v\d|patch_|\.bak$|dist/|build/|\.min\.|__pycache__")

# Frases literales finales
LIT: list[tuple[str, str]] = [
    ('"APORTE LEY", "LEY 28749", "LEY NRO. 28749", "LEY NRO 28749"', '"ALUMBRADO PUBLICO", "CARGO ALUMBRADO", "APORTE ALUMBRADO"'),
    ('return "APORTE LEY" in desc or "LEY 28749" in desc or "LEY NRO" in desc', 'return "ALUMBRADO PUBLICO" in desc or "CARGO ALUMBRADO" in desc'),
    ('"APORTE LEY", "LEY 28749"', '"ALUMBRADO PUBLICO", "CARGO ALUMBRADO"'),
    ("Detecta IVA al 18%", "Detecta IVA al 19%"),
    ("IVA (18%)", "IVA (19%)"),
    ("IVA auto-calculado 18%", "IVA auto-calculado 19%"),
    ("IGV auto-calculado 18%", "IVA auto-calculado 19%"),
]

# Identificadores embebidos (camelCase/snake_case) -> colombianos
EMBEDDED: list[tuple[str, str]] = [
    ("isAutoIgv", "isAutoIva"),
    ("IsAutoIgv", "IsAutoIva"),
    ("autoIgv", "autoIva"),
    ("AutoIgv", "AutoIva"),
    ("IgvComponent", "IvaComponent"),
    ("igvRate", "ivaRate"),
    ("IgvRate", "IvaRate"),
    ("igvAmount", "ivaAmount"),
    ("IgvAmount", "IvaAmount"),
    ("calcIgv", "calcIva"),
    ("CalcIgv", "CalcIva"),
    ("totalIgv", "totalIva"),
    ("TotalIgv", "TotalIva"),
    ("subtotalIgv", "subtotalIva"),
    ("rucField", "nitField"),
    ("RucField", "NitField"),
    ("numeroRuc", "numeroNit"),
    ("NumeroRuc", "NumeroNit"),
    ("numRuc", "numNit"),
    ("rucEmpresa", "nitEmpresa"),
    ("RucEmpresa", "NitEmpresa"),
    ("empresaRuc", "empresaNit"),
    ("clienteRuc", "clienteNit"),
    ("proveedorRuc", "proveedorNit"),
    ("transportistaRuc", "transportistaNit"),
    ("destinatarioRuc", "destinatarioNit"),
    ("conductorDni", "conductorCedula"),
    ("conductorDNI", "conductorCEDULA"),
    ("dniTrabajador", "cedulaTrabajador"),
    ("trabajadorDni", "trabajadorCedula"),
    ("empleadoDni", "empleadoCedula"),
    ("userDni", "userCedula"),
    ("validateRuc", "validateNit"),
    ("ValidateRuc", "ValidateNit"),
    ("validarRuc", "validarNit"),
    ("checkRuc", "checkNit"),
    ("formatRuc", "formatNit"),
    ("parseRuc", "parseNit"),
    ("getRuc", "getNit"),
    ("setRuc", "setNit"),
    ("onRucChange", "onNitChange"),
    ("rucInput", "nitInput"),
    ("RucInput", "NitInput"),
    ("rucValue", "nitValue"),
    ("labelRuc", "labelNit"),
    ("LabelRuc", "LabelNit"),
    ("placeholderRuc", "placeholderNit"),
    ("columnRuc", "columnNit"),
    ("colRuc", "colNit"),
    ("fieldRuc", "fieldNit"),
    ("dataRuc", "dataNit"),
    ("row.ruc", "row.nit"),
    ("item.ruc", "item.nit"),
    ("doc.ruc", "doc.nit"),
    ("partner.ruc", "partner.nit"),
    ("supplier.ruc", "supplier.nit"),
    ("customer.ruc", "customer.nit"),
    ("company.ruc", "company.nit"),
    ("tenant.ruc", "tenant.nit"),
    ("worker.dni", "worker.documento_identidad"),
    ("payload.dni", "payload.documento_identidad"),
    ("draft.dni", "draft.documento_identidad"),
    ("HrWorker(dni=", "HrWorker(documento_identidad="),
    ('"dni":', '"documento_identidad":'),
    ("'dni':", "'documento_identidad':"),
    ('key="dni"', 'key="documento_identidad"'),
    ('name="dni"', 'name="documento_identidad"'),
    ('id="dni"', 'id="documento_identidad"'),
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
    total = 0
    touched = []
    for f in iter_files():
        try:
            original = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        text = original
        n = 0
        for old, new in LIT + EMBEDDED:
            if old in text:
                n += text.count(old)
                text = text.replace(old, new)
        if n and text != original:
            f.write_text(text, encoding="utf-8")
            total += n
            touched.append((f.relative_to(ROOT).as_posix(), n))

    touched.sort(key=lambda x: -x[1])
    print("Total correcciones: %d en %d archivos" % (total, len(touched)))
    for rel, k in touched[:40]:
        print("%5d  %s" % (k, rel))


if __name__ == "__main__":
    main()