"""Repara la corrupcion causada por el reemplazo CCI -> cuenta bancaria.

Restaura palabras que contenian 'CCI': PRODUCCION, EXTRACCION, DETECCION,
INFRACCIONES, PROTECCION, etc. y normaliza referencias reales de cuentas
bancarias (Colombia no usa el codigo CCI peruano de 20 digitos).
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ["src", "frontend/src", "scripts", "tests"]
EXTS = {".py", ".ts", ".tsx", ".js"}

FIXES = [
    ("cuenta bancariaON", "CCION"),
    ("cuenta bancariaÓN", "CCIÓN"),
    ("cuenta bancariaONES", "CCIONES"),
    ("cuenta bancariaO", "CCIO"),
    ("cuenta bancariaI", "CCII"),
    ("cuenta bancariaE", "CCIE"),
    ("cuenta bancariaU", "CCIU"),
    ("cuenta bancariaA", "CCIA"),
]

# Referencias reales al CCI peruano -> cuenta bancaria colombiana
CCI_FIXES = [
    ('gemini_data.get("cuenta bancaria") or gemini_data.get("cuenta_bancaria")', 'gemini_data.get("cuenta_bancaria")'),
    ('gemini_data.get("cuenta bancaria") or gemini_data.get("cci")', 'gemini_data.get("cuenta_bancaria")'),
    ('r"' + chr(92) + "bcuenta bancaria" + chr(92) + 's*[:=]?' + chr(92) + 's*(' + chr(92) + 'd{20})' + chr(92) + 'b"', 'r"' + chr(92) + "bcuenta" + chr(92) + 's+(?:bancaria|ahorros|corriente|sueldo)' + chr(92) + 's*[:=]?' + chr(92) + 's*(' + chr(92) + 'd{10,20})' + chr(92) + 'b"'),
    ('draft.cuenta_bancaria or draft.cci', 'draft.cuenta_bancaria'),
    ('draft.cci or draft.cuenta_bancaria', 'draft.cuenta_bancaria'),
    ('cuenta bancaria/cuenta bancaria', 'cuenta bancaria'),
    ('AFP/ONP y cuenta bancaria', 'fondo de pensiones y cuenta bancaria'),
    ('"cci": gemini_data.get("cuenta_bancaria") or ""', '"cuenta_bancaria": gemini_data.get("cuenta_bancaria") or ""'),
]


def main() -> None:
    total = 0
    for d in DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.suffix.lower() not in EXTS or not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if "backups" in rel or "backup_" in rel or "_nuevo_temp" in rel:
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            original = text
            for old, new in FIXES + CCI_FIXES:
                if old in text:
                    total += text.count(old)
                    text = text.replace(old, new)
            if text != original:
                p.write_text(text, encoding="utf-8")
                print("reparado:", rel)
    print("Total correcciones:", total)


if __name__ == "__main__":
    main()