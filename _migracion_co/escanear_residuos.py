"""Escaneo final de residuos peruanos con limites de palabra."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ["src", "frontend/src", "scripts", "tests", "alembic", "migrations"]
EXTS = {".py", ".ts", ".tsx", ".js", ".json", ".sql"}
EXCLUDE = re.compile(r"node_modules|backups|backup_|_nuevo_temp|fix_v\d|patch_|\.bak$|dist/|build/|\.min\.|__pycache__")

BS = chr(92)
MARKERS = [
    ("SUNAT/sunat/Sunat", BS + "b(SUNAT|Sunat|sunat)" + BS + "b"),
    ("IGV/igv", BS + "b(IGV|igv)" + BS + "b"),
    ("PEN/pen", BS + "b(PEN|pen)" + BS + "b"),
    ("RUC/ruc", BS + "b(RUC|ruc)" + BS + "b"),
    ("PCGE/pcge", BS + "b(PCGE|pcge)" + BS + "b"),
    ("detraccion", BS + "bdetraccion" + BS + "b"),
    ("percepcion", BS + "bpercepcion" + BS + "b"),
    ("essalud", BS + "b(EsSalud|Essalud|essalud)" + BS + "b"),
    ("reniec", BS + "b(Reniec|RENIEC|reniec)" + BS + "b"),
    ("cts", BS + "b(CTS|cts)" + BS + "b"),
    ("gratificacion", BS + "b(GRATIF|Gratif|gratif)" + BS + "w*"),
    ("uit", BS + "b(UIT|uit)" + BS + "b"),
    ("onp", BS + "bONP" + BS + "b"),
    ("afp", BS + "bAFP" + BS + "b"),
    ("tipo_cambio", "tipo_cambio"),
    ("debe_mn/haber_mn", "(debe_mn|haber_mn)"),
    ("comp_tipo", "comp_tipo"),
    ("PLE/ple", BS + "b(PLE|ple)" + BS + "b"),
    ("SIRE/sire/rvie", BS + "b(SIRE|sire|RVIE|rvie)" + BS + "b"),
    ("peru", BS + "b(Peru|PERU|peru|peruano|Peruano)" + BS + "b"),
    ("dni", BS + "b(DNI|dni)" + BS + "b"),
    ("soles S/", "S" + chr(47)),
    ("tarifa 18%", "(0[.,]1525|1[.,]18|18%)"),
    ("MTPE/DL728/Ley28749", "(MTPE|DL_?728|Ley 28749|28749)"),
    ("reguladores PE", "(SUNASS|OSIPTEL|FOSE|FISE|SPOT)"),
    ("cdr", BS + "b(CDR|cdr)" + BS + "b"),
    ("sunat_submissions", "sunat_submissions"),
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

    total_hits = 0
    report: list[tuple[str, dict[str, int]]] = []
    for f in sorted(files):
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        hits: dict[str, int] = {}
        for label, pattern in MARKERS:
            n = len(re.findall(pattern, text))
            if n:
                hits[label] = n
        if hits:
            total_hits += sum(hits.values())
            report.append((f.relative_to(ROOT).as_posix(), hits))

    print("Archivos escaneados: %d | Con residuos: %d | Hits totales: %d" % (len(files), len(report), total_hits))
    for rel, hits in sorted(report, key=lambda x: -sum(x[1].values())):
        detail = ", ".join("%s:%d" % (k, v) for k, v in sorted(hits.items(), key=lambda x: -x[1]))
        print("%5d  %s" % (sum(hits.values()), rel))
        print("        [%s]" % detail)


if __name__ == "__main__":
    main()