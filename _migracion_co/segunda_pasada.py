"""Segunda pasada: corrige el bug de reglas regex y limpia los residuos
restantes con limites de palabra seguros."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ["src", "frontend/src", "scripts", "tests", "alembic", "migrations"]
EXTS = {".py", ".ts", ".tsx", ".js", ".json", ".sql"}
EXCLUDE = re.compile(r"node_modules|backups|backup_|_nuevo_temp|fix_v\d|patch_|\.bak$|dist/|build/|\.min\.|__pycache__")

BS = chr(92)

# (regex_pattern, replacement) - todos con limites de palabra
RX: list[tuple[str, str]] = [
    # SUNAT -> DIAN
    (BS + "b(SUNAT|Sunat|sunat)" + BS + "b", lambda m: {"SUNAT": "DIAN", "Sunat": "Dian", "sunat": "dian"}[m.group(0)]),
    # RUC -> NIT
    (BS + "b(RUC|ruc)" + BS + "b", lambda m: "NIT" if m.group(0) == "RUC" else "nit"),
    # IGV -> IVA
    (BS + "b(IGV|igv)" + BS + "b", lambda m: "IVA" if m.group(0) == "IGV" else "iva"),
    # PEN -> COP (moneda)
    (BS + "bPEN" + BS + "b", "COP"),
    # Conceptos laborales
    (BS + "b(CTS|cts)" + BS + "b", lambda m: "CESANTIAS" if m.group(0) == "CTS" else "cesantias"),
    (BS + "b(UIT|uit)" + BS + "b", lambda m: "UVT" if m.group(0) == "UIT" else "uvt"),
    (BS + "bONP" + BS + "b", "COLPENSIONES"),
    (BS + "bonp" + BS + "b", "colpensiones"),
    (BS + "bAFP" + BS + "b", "FONDO_PENSION"),
    (BS + "bafp" + BS + "b", "fondo_pension"),
    (BS + "b(EsSalud|Essalud)" + BS + "b", "EPS"),
    (BS + "bessalud" + BS + "b", "aporte_salud"),
    (BS + "bgratif" + BS + "w*", "prima_servicios"),
    (BS + "bGratif" + BS + "w*", "Prima_servicios"),
    (BS + "bGRATIF" + BS + "w*", "PRIMA_SERVICIOS"),
    # Identificacion
    (BS + "bDNI" + BS + "b", "CEDULA"),
    (BS + "bdni" + BS + "b", "cedula"),
    (BS + "b(Reniec|RENIEC|reniec)" + BS + "b", lambda m: {"Reniec": "Registraduria", "RENIEC": "REGISTRADURIA", "reniec": "registraduria"}[m.group(0)]),
    # Libros / formatos
    (BS + "b(PLE|ple)" + BS + "b", lambda m: "FORMATO_DIAN" if m.group(0) == "PLE" else "formato_dian"),
    (BS + "b(SIRE|RVIE)" + BS + "b", "RADIAN"),
    (BS + "b(sire|rvie)" + BS + "b", "radian"),
    (BS + "b(CDR|cdr)" + BS + "b", lambda m: "CUD" if m.group(0) == "CDR" else "cud"),
    # Pais
    (BS + "bperuano" + BS + "b", "colombiano"),
    (BS + "bPeruano" + BS + "b", "Colombiano"),
    (BS + "bPERU" + BS + "b", "COLOMBIA"),
    (BS + "bPeru" + BS + "b", "Colombia"),
    (BS + "bperu" + BS + "b", "colombia"),
    # Reguladores y leyes peruanas -> colombianos
    (BS + "bSUNASS" + BS + "b", "SSPD"),
    (BS + "bOSIPTEL" + BS + "b", "CRC"),
    (BS + "bFITEL" + BS + "b", "FONTEL"),
    (BS + "bFOSE" + BS + "b", "FAZNI"),
    (BS + "bFISE" + BS + "b", "FAZNI"),
    (BS + "bSPOT" + BS + "b", "RETENCIONES"),
    (BS + "bMTPE" + BS + "b", "MINTRABAJO"),
    (BS + "bDL_728" + BS + "b", "CST"),
    (BS + "bLey 28749" + BS + "b", "Ordenanza municipal de alumbrado"),
    (BS + "bAporte Ley 28749" + BS + "b", "Cargo de alumbrado publico"),
]

# Frases literarias especificas (antes que regex genericas)
LIT: list[tuple[str, str]] = [
    ("NO CORRESPONDE AL 18", "NO CORRESPONDE AL 19"),
    ("corresponde al 18", "corresponde al 19"),
    ("IGV 18%", "IVA 19%"),
    ("IVA 18%", "IVA 19%"),
    ("tarifa del 18%", "tarifa del 19%"),
    ("18% sobre subtotal", "19% sobre subtotal"),
    ("equivalente a 18%", "equivalente a 19%"),
    ("S/", "$ "),
    ("S/" + chr(36), "$" + chr(36)),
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
        for old, new in LIT:
            if old in text:
                n += text.count(old)
                text = text.replace(old, new)
        for pat, rep in RX:
            text, k = re.subn(pat, rep, text)
            n += k
        if n and text != original:
            f.write_text(text, encoding="utf-8")
            total += n
            touched.append((f.relative_to(ROOT).as_posix(), n))

    touched.sort(key=lambda x: -x[1])
    print("Total correcciones: %d en %d archivos" % (total, len(touched)))
    for rel, k in touched[:60]:
        print("%5d  %s" % (k, rel))


if __name__ == "__main__":
    main()