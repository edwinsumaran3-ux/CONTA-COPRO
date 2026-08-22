"""Detecta codigos de cuenta corruptos por el remapeo masivo
(reemplazo + digitos residuales pegados)."""
import re
from pathlib import Path

ROOT = Path(".")
DIRS = ["src", "frontend/src", "scripts", "tests"]
EXTS = {".py", ".ts", ".tsx", ".js", ".json", ".sql"}
EXCLUDE = re.compile(r"node_modules|backups|backup_|_nuevo_temp|fix_v\d|patch_|\.bak$|__pycache__")

# Codigos nuevos correctos seguidos de digitos extra = corrupcion
PAT = re.compile(
    r'"(143505|220505|240805|130505|519595|429595|238005|513595|513530|513506|513540|514505|516010|516015|516025|516030|710501|613505|510506|510527|510568|510569|510570|510572|250505|237005|237006|236520|236705|251005|251010|251015|251020)(\d{1,3})"'
)

for d in DIRS:
    base = ROOT / d
    if not base.exists():
        continue
    for p in base.rglob("*"):
        if p.suffix.lower() not in EXTS or not p.is_file():
            continue
        rel = p.as_posix()
        if EXCLUDE.search(rel):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for m in PAT.finditer(text):
            line_no = text.count(chr(10), 0, m.start()) + 1
            line = text.splitlines()[line_no - 1].strip()[:140]
            print(f"{rel}:{line_no}: ...{m.group(0)}... | {line}")