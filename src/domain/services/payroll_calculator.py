"""Calculadora de nomina - Colombia.

Liquidacion del empleado conforme al sistema de seguridad social
colombiano (Ley 100 de 1993) y la retencion en la fuente del
articulo 383 del Estatuto Tributario (procedimiento 1, tabla en UVT).
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

# Valores legales configurables (actualizar cada ano)
SMMLV = Decimal("1623500")   # Salario minimo legal mensual vigente
UVT = Decimal("53506")       # Unidad de Valor Tributario


def _round(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def retencion_en_la_fuente(salario: Decimal, uvt: Decimal = UVT) -> Decimal:
    """Retencion en la fuente por rentas de trabajo - Procedimiento 1
    (art. 383 Estatuto Tributario). Tabla en UVT."""
    base_uvt = (salario / uvt).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if base_uvt <= 95:
        impuesto_uvt = Decimal("0")
    elif base_uvt <= 150:
        impuesto_uvt = (base_uvt - 95) * Decimal("0.19")
    elif base_uvt <= 360:
        impuesto_uvt = (base_uvt - 150) * Decimal("0.28") + 10
    elif base_uvt <= 640:
        impuesto_uvt = (base_uvt - 360) * Decimal("0.33") + 69
    elif base_uvt <= 945:
        impuesto_uvt = (base_uvt - 640) * Decimal("0.35") + 162
    elif base_uvt <= 2300:
        impuesto_uvt = (base_uvt - 945) * Decimal("0.37") + 268
    else:
        impuesto_uvt = (base_uvt - 2300) * Decimal("0.39") + 868
    return _round(impuesto_uvt * uvt)


class PayrollCalculator:
    """Liquidacion mensual del empleado (descuentos de seguridad social)."""

    def calculate_liquid(self, salary: Decimal, tasa_pension: Decimal | None = None):
        """Calcula el neto del empleado con los descuentos obligatorios.

        - Pension del empleado: 4% del salario (Ley 100 de 1993).
        - EPS del empleado: 4% del salario.
        - Fondo de Solidaridad Pensional (FSP): 1%-20% segun SMMLV
          (Ley 797 de 2003), aplicable desde 4 SMMLV.
        - Retencion en la fuente: tabla art. 383 ET en UVT.
        """
        tasa_pension = tasa_pension or Decimal("0.04")

        pension = _round(salary * tasa_pension)
        eps = _round(salary * Decimal("0.04"))

        smmlv_ratio = salary / SMMLV
        if smmlv_ratio < 4:
            fsp = Decimal("0.00")
        elif smmlv_ratio <= 16:
            fsp = _round(salary * Decimal("0.01"))
        elif smmlv_ratio <= 17:
            fsp = _round(salary * Decimal("0.02"))
        elif smmlv_ratio <= 18:
            fsp = _round(salary * Decimal("0.03"))
        elif smmlv_ratio <= 19:
            fsp = _round(salary * Decimal("0.04"))
        elif smmlv_ratio <= 20:
            fsp = _round(salary * Decimal("0.05"))
        else:
            fsp = _round(salary * Decimal("0.20"))

        retefuente = retencion_en_la_fuente(salary)

        neto = salary - pension - eps - fsp - retefuente

        return {
            "bruta": salary,
            "neta": neto,
            "pension": pension,
            "eps": eps,
            "fondo_solidaridad": fsp,
            "retefuente": retefuente,
        }