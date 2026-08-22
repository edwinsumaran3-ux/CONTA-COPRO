"""
The Ledger Engine - Unit A: Classification & Journal Entry Agent
Nucleo contable: genera asientos JSON validados contra el PUC
(Plan Unico de Cuentas, Decreto 2650 de 1993).
"""

from __future__ import annotations

from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field

# UVT vigente (actualizar cada ano segun decreto)
UVT = Decimal("53506")


class TransactionType(str, Enum):
    FACTURA = "FACTURA"
    HONORARIOS = "HONORARIOS"
    NOTA_CREDITO = "NOTA_CREDITO"
    NOTA_DEBITO = "NOTA_DEBITO"
    DOCUMENTO_EQUIVALENTE = "DOCUMENTO_EQUIVALENTE"
    TRANSFERENCIA_BANCARIA = "TRANSFERENCIA_BANCARIA"
    CHEQUE = "CHEQUE"
    EFECTIVO = "EFECTIVO"
    CONTRATO_LABORAL = "CONTRATO_LABORAL"
    LIQUIDACION = "LIQUIDACION"


class PUCAccountClass(str, Enum):
    """Clases principales del Plan Unico de Cuentas (Decreto 2650)."""
    ACTIVO = "1"
    PASIVO = "2"
    PATRIMONIO = "3"
    INGRESOS = "4"
    GASTOS = "5"
    COSTOS_VENTAS = "6"
    COSTOS_PRODUCCION = "7"


class JournalLine(BaseModel):
    cuenta: str = Field(..., description="Codigo contable PUC")
    debe: Decimal = Field(Decimal("0.00"), ge=0)
    haber: Decimal = Field(Decimal("0.00"), ge=0)
    glosa: str = Field(default="", max_length=200)
    centro_costo: str | None = None
    nit_contraparte: str | None = None


class AsientoContable(BaseModel):
    """Asiento de destino automatico para gastos clase 5/6."""
    cuenta_origen: str = Field(..., description="Cuenta del gasto")
    cuenta_destino: str = Field(..., description="Cuenta analitica del centro de costo")
    monto: Decimal


class RetencionHonorarios(BaseModel):
    """Retencion en la fuente sobre honorarios (art. 408 ET, literal b):
    tarifa 10% aplicable a pagos iguales o superiores a 4 UVT."""
    monto_bruto: Decimal
    tasa_retencion: Decimal = Decimal("0.10")
    monto_retencion: Decimal
    monto_neto: Decimal
    requiere_retension: bool = Field(default=False, description="True si el pago alcanza 4 UVT")


class ClassificationOutput(BaseModel):
    """Output Unit A: Clasificacion y generacion de asiento."""
    transaction_id: str
    tipo_documento: TransactionType
    monto_total: Decimal
    iva_detectado: bool = False
    iva_monto: Decimal = Decimal("0.00")
    asiento_principal: list[JournalLine]
    asientos_destino: list[AsientoContable] = Field(default_factory=list)
    retension_honorarios: RetencionHonorarios | None = None
    validaciones_puc: list[str] = Field(default_factory=list)
    alertas: list[str] = Field(default_factory=list)


class ClassificationAgent:
    """
    Unit A: Agente de Clasificacion y Asiento.

    Regla de oro: todo gasto de las clases 5/6 genera automaticamente su
    destino analitico al centro de costo correspondiente.

    Validaciones:
      Factura de venta → verificar IVA 19% (art. 468 ET)
      Honorarios → calcular retencion en la fuente 10% (art. 408 ET)
    """

    def classify_transaction(
        self,
        transaction_type: TransactionType,
        amount: Decimal,
        iva_included: bool = True,
        has_cost_center: bool = False,
        cost_center_code: str | None = None,
    ) -> ClassificationOutput:
        """Clasifica la transaccion y genera el asiento automatico."""

        iva_monto = Decimal("0.00")
        iva_detectado = False

        if transaction_type == TransactionType.FACTURA and iva_included:
            iva_detectado = True
            # IVA = Monto * 0.19 (tarifa general, art. 468 Estatuto Tributario)
            iva_monto = (amount * Decimal("0.19")).quantize(Decimal("0.01"))

        # Asiento principal segun tipo
        asiento_principal = self._generate_primary_entry(
            transaction_type=transaction_type,
            amount=amount,
            iva_monto=iva_monto,
            cost_center=cost_center_code,
        )

        # Si es gasto, generar destino analitico automatico
        asientos_destino: list[AsientoContable] = []
        if transaction_type in {TransactionType.FACTURA, TransactionType.DOCUMENTO_EQUIVALENTE}:
            asientos_destino = self._generate_expense_destination_entries(
                amount=amount,
                cost_center=cost_center_code or "DEFAULT",
            )

        # Honorarios: retencion en la fuente art. 408 ET
        retencion = None
        if transaction_type == TransactionType.HONORARIOS:
            retencion = self._calculate_retencion_honorarios(amount)

        validaciones = self._validate_against_puc(asiento_principal)
        alertas = []
        if not has_cost_center and any(
            line.cuenta.startswith(("5", "6")) for line in asiento_principal
        ):
            alertas.append("Gasto registrado sin centro de costo asignado")

        return ClassificationOutput(
            transaction_id=f"TXN-{int(amount)}-{transaction_type.value}",
            tipo_documento=transaction_type,
            monto_total=amount,
            iva_detectado=iva_detectado,
            iva_monto=iva_monto,
            asiento_principal=asiento_principal,
            asientos_destino=asientos_destino,
            retension_honorarios=retencion,
            validaciones_puc=validaciones,
            alertas=alertas,
        )

    def _generate_primary_entry(
        self,
        transaction_type: TransactionType,
        amount: Decimal,
        iva_monto: Decimal,
        cost_center: str | None,
    ) -> list[JournalLine]:
        """Genera las lineas del asiento principal segun el tipo de transaccion."""

        if transaction_type == TransactionType.FACTURA:
            subtotal = amount - iva_monto if iva_monto else amount
            return [
                JournalLine(
                    cuenta="143505",
                    debe=subtotal,
                    haber=Decimal("0.00"),
                    glosa="Compra de mercancias",
                    centro_costo=cost_center or "DEFAULT",
                ),
                JournalLine(
                    cuenta="240805",
                    debe=iva_monto,
                    haber=Decimal("0.00"),
                    glosa="IVA descontable - Credito fiscal",
                    centro_costo=cost_center,
                ),
                JournalLine(
                    cuenta="220505",
                    debe=Decimal("0.00"),
                    haber=amount,
                    glosa="Proveedores nacionales - Facturas por pagar",
                ),
            ]

        elif transaction_type == TransactionType.HONORARIOS:
            return [
                JournalLine(
                    cuenta="511005",
                    debe=amount,
                    haber=Decimal("0.00"),
                    glosa="Honorarios / asesorias y consultoria",
                    centro_costo=cost_center or "ADMIN",
                ),
                JournalLine(
                    cuenta="238005",
                    debe=Decimal("0.00"),
                    haber=amount,
                    glosa="Honorarios por pagar",
                ),
            ]

        else:
            # Caso generico
            return [
                JournalLine(
                    cuenta="519595",
                    debe=amount,
                    haber=Decimal("0.00"),
                    glosa=f"Transaccion {transaction_type.value}",
                    centro_costo=cost_center,
                ),
                JournalLine(
                    cuenta="238005",
                    debe=Decimal("0.00"),
                    haber=amount,
                    glosa="Pasivo generico",
                ),
            ]

    def _generate_expense_destination_entries(
        self,
        amount: Decimal,
        cost_center: str,
    ) -> list[AsientoContable]:
        """Regla de oro: gasto de operacion → destino analitico por centro de costo."""
        return [
            AsientoContable(
                cuenta_origen="519595",
                cuenta_destino=f"CC-{cost_center}",
                monto=amount,
            ),
        ]

    def _calculate_retencion_honorarios(
        self,
        gross_amount: Decimal,
    ) -> RetencionHonorarios:
        """Retencion en la fuente sobre honorarios (art. 408 ET, literal b):
        tarifa del 10%, aplicable cuando el pago es igual o superior a 4 UVT."""
        tasa = Decimal("0.10")
        retencion = (gross_amount * tasa).quantize(Decimal("0.01"))
        neto = gross_amount - retencion
        umbral_4_uvt = 4 * UVT
        requiere = gross_amount >= umbral_4_uvt

        return RetencionHonorarios(
            monto_bruto=gross_amount,
            tasa_retencion=tasa,
            monto_retencion=retencion,
            monto_neto=neto,
            requiere_retension=requiere,
        )

    def _validate_against_puc(self, lines: list[JournalLine]) -> list[str]:
        """Valida el asiento contra el PUC (partida doble y centro de costo)."""
        validaciones = []
        total_debe = sum(line.debe for line in lines)
        total_haber = sum(line.haber for line in lines)

        if total_debe != total_haber:
            validaciones.append(
                f"ALERTA: Desbalance Debe={total_debe} vs Haber={total_haber}"
            )

        expense_lines = [line for line in lines if line.cuenta.startswith(("5", "6"))]
        if expense_lines and not any(line.centro_costo for line in expense_lines):
            validaciones.append("ALERTA: Gastos sin centro de costo")

        return validaciones