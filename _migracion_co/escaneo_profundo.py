"""Escaneo profundo: busca residuos peruanos en CUALQUIER posicion
(incluidos identificadores camelCase), sin limites de palabra."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ["src", "frontend/src", "scripts", "tests", "alembic", "migrations"]
EXTS = {".py", ".ts", ".tsx", ".js", ".json", ".sql"}
EXCLUDE = re.compile(r"node_modules|backups|backup_|_nuevo_temp|fix_v\d|patch_|\.bak$|dist/|build/|\.min\.|__pycache__")

TOKENS = [
    "sunat", "igv", "ruc", "pcge", "detraccion", "percepcion", "essalud",
    "reniec", "cts", "gratif", "uit", "onp", "afp", "tipo_cambio", "debe_mn",
    "haber_mn", "comp_tipo", "ple", "sire", "rvie", "peru", "dni", "cdr",
    "28749", "dl_728", "mtpe", "sunass", "osiptel", "fose", "fise", "spot",
]


def main() -> None:
    files: list[Path] = []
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
            files.append(p)

    total = 0
    report = []
    for f in sorted(files):
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        low = text.lower()
        hits: dict[str, int] = {}
        for tok in TOKENS:
            n = low.count(tok)
            if n:
                hits[tok] = n
        # S/ soles y tarifa 18%
        n = len(re.findall(r"S" + chr(47), text))
        if n:
            hits["S/"] = n
        n = len(re.findall(r"18%", text))
        if n:
            hits["18%"] = n
        if hits:
            total += sum(hits.values())
            report.append((f.relative_to(ROOT).as_posix(), hits))

    print("Archivos escaneados: %d | Con residuos: %d | Hits: %d" % (len(files), len(report), total))
    for rel, hits in sorted(report, key=lambda x: -sum(x[1].values())):
        detail = ", ".join("%s:%d" % (k, v) for k, v in sorted(hits.items(), key=lambda x: -x[1]))
        print("%5d  %s  [%s]" % (sum(hits.values()), rel, detail))


if __name__ == "__main__":
    main()