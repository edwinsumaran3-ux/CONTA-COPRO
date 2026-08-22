"""Quinta pasada: alinea hr.py con el modelo (documento_identidad) y
ajusta validaciones de cedula colombiana (6-10 digitos)."""
from __future__ import annotations

from pathlib import Path

P = Path("src/api/routes/hr.py")
text = P.read_text(encoding="utf-8")

FIXES = [
    # Modelo HrWorker usa documento_identidad
    ("cedula=payload.cedula,", "documento_identidad=payload.cedula,"),
    ('"cedula": row.cedula,', '"cedula": row.documento_identidad,'),
    ('"cedula": worker.cedula,', '"cedula": worker.documento_identidad,'),
    ('f"con CEDULA {worker.cedula}.', 'f"con CEDULA {worker.documento_identidad}.'),
    ('f"contrato-{worker.cedula}.pdf"', 'f"contrato-{worker.documento_identidad}.pdf"'),
    ('f"paquete-contratacion-{worker.cedula}.zip"', 'f"paquete-contratacion-{worker.documento_identidad}.zip"'),
    # Validaciones de cedula colombiana (6-10 digitos)
    ('cedula: str = Field(min_length=8, max_length=8)', 'cedula: str = Field(min_length=6, max_length=10)'),
    ('"dni_format_ok": len(payload.cedula) == 8,', '"cedula_format_ok": 6 <= len(payload.cedula) <= 10,'),
    ('raise HTTPException(status_code=422, detail="CEDULA debe tener 8 digitos numericos")', 'raise HTTPException(status_code=422, detail="CEDULA debe tener entre 6 y 10 digitos numericos")'),
    # Duplicado de cuenta_bancaria en extract_cv
    ('"cuenta_bancaria": gemini_data.get("cuenta_bancaria") or "",' + chr(10) + '                        "cuenta_bancaria": gemini_data.get("cuenta_bancaria") or "",', '"cuenta_bancaria": gemini_data.get("cuenta_bancaria") or "",'),
]

count = 0
for old, new in FIXES:
    if old in text:
        count += text.count(old)
        text = text.replace(old, new)

P.write_text(text, encoding="utf-8")
print("Correcciones hr.py:", count)