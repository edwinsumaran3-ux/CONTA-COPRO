"""Verifica sintaxis de todos los .py del proyecto (excluye backups)."""
from __future__ import annotations

import py_compile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ["src", "tests", "scripts", "alembic", "migrations"]

def main() -> None:
    bad: list[tuple[str, str]] = []
    total = 0
    for d in DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*.py"):
            rel = p.relative_to(ROOT).as_posix()
            if "backups" in rel or "backup_" in rel or "_nuevo_temp" in rel or rel.startswith("fix_v") or rel.startswith("patch_"):
                continue
            total += 1
            try:
                py_compile.compile(str(p), doraise=True)
            except Exception as exc:
                bad.append((rel, str(exc)))
    print("Archivos verificados: %d | Con errores: %d" % (total, len(bad)))
    for rel, err in bad[:40]:
        print("---", rel)
        print("   ", err.splitlines()[-1] if err else "")

if __name__ == "__main__":
    main()