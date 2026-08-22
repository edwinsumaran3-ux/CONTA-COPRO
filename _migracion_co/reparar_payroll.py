"""Repara strings con saltos de linea literales en payroll_service.py."""
from pathlib import Path

P = Path("src/application/services/payroll_service.py")
NL = chr(10)
text = P.read_text(encoding="utf-8")

fixes = [
    (
        'f.write("HEADER|ACH|CONTA_PRO|" + datetime.now().strftime("%Y-%m-%d") + "' + NL + '")',
        'f.write("HEADER|ACH|CONTA_PRO|" + datetime.now().strftime("%Y-%m-%d") + NL)',
    ),
    (
        'line = f"DETAIL|{worker.documento_identidad}|{worker.cuenta_bancaria}|{neto}|{worker.nombres} {worker.apellidos}' + NL + '"' + NL + '                    f.write(line)',
        'line = f"DETAIL|{worker.documento_identidad}|{worker.cuenta_bancaria}|{neto}|{worker.nombres} {worker.apellidos}{NL}"' + NL + '                    f.write(line)',
    ),
    (
        'f.write("TRAILER|TOTAL_REGISTROS' + NL + '")',
        'f.write("TRAILER|TOTAL_REGISTROS{NL}")',
    ),
    (
        'f.write("1|CONTA_PRO|NIT_EMPRESA|" + periodo.replace("-", "") + "' + NL + '")',
        'f.write("1|CONTA_PRO|NIT_EMPRESA|" + periodo.replace("-", "") + NL)',
    ),
    (
        'f"|{sueldo}|{pension_empleado}|{pension_empleador}|{eps_empleado}|{eps_empleador}|{arl}' + NL + '"' + NL + '                )',
        'f"|{sueldo}|{pension_empleado}|{pension_empleador}|{eps_empleado}|{eps_empleador}|{arl}{NL}"' + NL + '                )',
    ),
]

count = 0
for old, new in fixes:
    if old in text:
        text = text.replace(old, new)
        count += 1

# Definir NL al inicio del modulo (despues de los imports de reportlab try/except)
anchor = "try:" + NL + "    from weasyprint import HTML"
if "NL = chr(10)" not in text:
    text = text.replace(
        anchor,
        "NL = chr(10)  # salto de linea para archivos planos" + NL + NL + anchor,
        1,
    )

P.write_text(text, encoding="utf-8")
print("Bloques reparados:", count)