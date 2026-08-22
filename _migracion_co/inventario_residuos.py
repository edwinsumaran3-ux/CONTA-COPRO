"""Inventario de residuos peruanos en el código fuente.

Escanea src/, frontend/, scripts/, tests/, alembic/, migrations/, config/
buscando marcadores peruanos (SUNAT, IGV, PEN, PCGE, detracciones, etc.)
y reporta conteos por archivo.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ["src", "frontend", "scripts", "tests", "alembic", "migrations", "config"]
EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".json", ".sql", ".ps1", ".sh", ".md", ".html", ".css"}
EXCLUDE = re.compile(r"node_modules|backups|backup_|_nuevo_temp|fix_v\d|patch_|\.bak$|dist/|build/")

# (etiqueta, regex)
MARKERS = [
    ("SUNAT", r"sunat"),
    ("IGV", r"\bigv\b"),
    ("PEN(moneda)", r"\bPEN\b"),
    ("soles(S/)", r"S/\s?\d|soles"),
    ("PERU", r"peruano|\bperu\b|\bPerú\b|laboral_peru"),
    ("PCGE", r"pcge"),
    ("RUC", r"\bruc\b"),
    ("detraccion", r"detraccion"),
    ("percepcion", r"percepcion"),
    ("Essalud", r"essalud"),
    ("RENIEC", r"reniec"),
    ("CTS", r"\bcts\b"),
    ("gratificacion", r"gratif"),
    ("UIT", r"\buit\b"),
    ("ONP", r"\bonp\b"),
    ("AFP", r"\bafp\b"),
    ("tipo_cambio", r"tipo_cambio"),
    ("PLE/SIRE", r"\bple\b|\bsire\b|rvie"),
    ("4ta categoria", r"cuarta categor|4ta cat|quinta categor|5ta cat"),
    ("DNI", r"\bdni\b"),
]

def main() -> None:
    files: list[Path] = []
    for d in SCAN_DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.suffix.lower() in EXTENSIONS and not EXCLUDE.search(p.as_posix()):
                files.append(p)

    total_by_marker: dict[str, int] = {}
    report: list[tuple[int, str, dict[str, int]]] = []

    for f in sorted(files):
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        hits: dict[str, int] = {}
        for label, pattern in MARKERS:
            n = len(re.findall(pattern, text, flags=re.IGNORECASE))
            if n:
                hits[label] = n
                total_by_marker[label] = total_by_marker.get(label, 0) + n
        if hits:
            report.append((sum(hits.values()), str(f.relative_to(ROOT)), hits))

    report.sort(key=lambda x: -x[0])
    print("=" * 100)
    print("INVENTARIO DE RESIDUOS PERUANOS")
    print("=" * 100)
    print(f"Archivos escaneados: {len(files)} | Archivos con residuos: {len(report)}\n")

    print("--- TOTALES POR MARCADOR ---")
    for label, _ in MARKERS:
        if total_by_marker.get(label):
            print(f"  {label:<18} {total_by_marker[label]:>6}")

    print("\n--- ARCHIVOS (ordenados por cantidad de residuos) ---")
    for count, rel, hits in report:
        detail = ", ".join(f"{k}:{v}" for k, v in sorted(hits.items(), key=lambda x: -x[1]))
        print(f"{count:>5}  {rel}")
        print(f"        [{detail}]")

if __name__ == "__main__":
    main()
