"""Escanea residuos de codigos PCGE peruanos en archivos activos (excluye .bak/backups)."""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src"

# Clases PCGE peruanas que NO existen como cuentas en el PUC colombiano usado por la app:
# 20-27 existencias, 33-34 activo fijo PCGE, 62-68 gastos gestion, 69 costo ventas,
# 70 ventas, 71-79 costos/ingresos PCGE, 91-98 analitica, 94/95 centros costo.
PATTERNS = [
    r'"70\d{2,5}"', r"'70\d{2,5}'",
    r'"69\d{2,5}"', r"'69\d{2,5}'",
    r'"65\d{2,5}"', r"'65\d{2,5}'",
    r'"75\d{2,5}"', r"'75\d{2,5}'",
    r'"79\d{2,5}"', r"'79\d{2,5}'",
    r'"9[1458]\d{2,5}"', r"'9[1458]\d{2,5}'",
    r'"6[2345678]\d{3,5}"', r"'6[2345678]\d{3,5}'",
    r'"2[01234567]\d{3,5}"', r"'2[01234567]\d{3,5}'",
    r'"3[34]\d{3,5}"', r"'3[34]\d{3,5}'",
    # codigos sueltos conocidos del legado peruano
    r'\b704101\b', r'\b6911\b', r'\b7599\b', r'\b65491\b', r'\b65921\b',
    r'"2011"', r"'2011'", r'"2012"', r"'2012'",
    r'"2411"', r"'2411'", r'"2412"', r"'2412'",
    r'"2521"', r"'2521'", r'"2522"', r"'2522'", r'"2523"', r"'2523'",
    r'"3336"', r"'3336'", r'"3337"', r"'3337'", r'"3334"', r"'3334'",
]

EXCLUDE = re.compile(r"[\\/](\.bak|backups|backup)|\.bak", re.IGNORECASE)
COMBINED = re.compile("|".join(PATTERNS))

hits: list[str] = []
for path in SRC.rglob("*"):
    if not path.is_file() or path.suffix.lower() not in {".py", ".ts", ".tsx"}:
        continue
    if EXCLUDE.search(str(path)):
        continue
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        continue
    for lineno, line in enumerate(lines, start=1):
        m = COMBINED.search(line)
        if m:
            hits.append(f"{path.relative_to(ROOT)}:{lineno}: {line.strip()[:160]}")

print(f"TOTAL_HITS={len(hits)}")
for h in hits:
    print(h)