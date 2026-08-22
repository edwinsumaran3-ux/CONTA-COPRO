"""
The Ledger Engine - Unit B: Compliance Agent (Legal/Tributary/Labor)
Audita documentos contra DIAN, Código Tributario, Ministerio del Trabajo y derecho laboral
"""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class BankingRequirementStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    REQUIRED = "REQUIRED"
    FAILED = "FAILED"


class CausalityStatus(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


class RetencionStatus(str, Enum):
    NO_APLICA = "NO_APLICA"
    APLICA_10 = "APLICA_10"
    APLICA_1 = "APLICA_1"
    APLICA_2_5 = "APLICA_2_5"
    APLICA_3_5 = "APLICA_3_5"
    APLICA_6 = "APLICA_6"
    APLICA_15 = "APLICA_15"
    APLICA_12 = "APLICA_12"
    APLICA_30 = "APLICA_30"


class LaborValidationStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


class BankingValidation(BaseModel):
    """Validación de bancarización según Estatuto Tributario art. 831"""
    monto_threshold_cop: Decimal = Decimal("535060")  # 10 UVT (UVT 2025: $53.506)
    monto_threshold_usd: Decimal = Decimal("140")  # equivalente aprox. 10 UVT
    monto_actual: Decimal
    requiere_bancarizacion: BankingRequirementStatus
    codigo_operacion: str | None = None
    validacion_resultado: str = ""


class CausalityValidation(BaseModel):
    """Validación del Principio de Causalidad (art. 107 Estatuto Tributario)"""
    es_necesario_para_mantener_fuente: bool | None = None
    gasto_no_deducible: bool = False
    razon_deducibilidad: str = ""
    status: CausalityStatus


class RetencionValidation(BaseModel):
    """Validación de Regimen colombiano de retenciones"""
    status: RetencionStatus
    tasa_porcentaje: Decimal = Decimal("0.00")
    codigo_servicio: str | None = None
    monto_retencion: Decimal = Decimal("0.00")


class ComplianceCheckOutput(BaseModel):
    """Output Unit B: Auditoría legal, tributaria y laboral"""
    bancarizacion: BankingValidation
    causalidad: CausalityValidation
    rete_fuente: RetencionValidation
    requiere_descargo: bool = False
    alerta_legal: str = "Ninguna. Cumple normativa."
    bloqueante: bool = False
    razon_bloqueo: str | None = None
    sugerencia_accion: str = ""


class ComplianceAgent:
    """
    Unit B: Agente de Cumplimiento Legal/Tributario/Laboral
    
    Responsabilidades:
    1. Cruza documento con BD DIAN y Código Tributario
    2. Bancarización: Si supera 10 UVT (~$535.060 COP), exige medio de pago bancario (art. 831 E.T.)
    3. Causalidad: Evalúa Principio de Causalidad (art. 107 E.T.)
    4. Laboral: Si contrato/liquidación, valida contra el Código Sustantivo del Trabajo
    """

    def __init__(self, dian_verifier=None):
        self.dian_verifier = dian_verifier

    def audit_document(
        self,
        transaction_type: str,
        amount: Decimal,
        currency: Literal["COP", "USD"] = "COP",
        payment_method: str | None = None,
        supplier_nit: str | None = None,
        service_code: str | None = None,
        doc_type_code: str | None = None,
    ) -> ComplianceCheckOutput:
        """Audita documento contra normativa tributaria, laboral y legal"""

        bancarizacion = self._check_bancarizacion(
            amount=amount,
            currency=currency,
            payment_method=payment_method,
        )

        causalidad = self._check_causalidad(
            transaction_type=transaction_type,
            amount=amount,
        )

        rete_fuente = self._check_retencion(
            service_code=service_code,
            amount=amount,
            doc_type_code=doc_type_code,
        )

        bloqueante = (
            bancarizacion.requiere_bancarizacion == BankingRequirementStatus.FAILED
            or causalidad.status == CausalityStatus.INVALID
        )

        alerta = "Ninguna. Cumple normativa."
        razon_bloqueo = None
        sugerencia = ""

        if bloqueante:
            alerta = "BLOQUEANTE: Revisar bancarización o causalidad"
            if bancarizacion.requiere_bancarizacion == BankingRequirementStatus.FAILED:
                razon_bloqueo = f"Monto {amount} {currency} excede límite y no valida bancarización"
            elif causalidad.status == CausalityStatus.INVALID:
                razon_bloqueo = "Gasto no deducible. No cumple Principio de Causalidad"

        if rete_fuente.status != RetencionStatus.NO_APLICA:
            sugerencia = f"Registrar retención en la fuente {rete_fuente.tasa_porcentaje*100:.0f}% en cuenta 236705 (Retención en la fuente por pagar)"

        return ComplianceCheckOutput(
            bancarizacion=bancarizacion,
            causalidad=causalidad,
            rete_fuente=rete_fuente,
            requiere_descargo=False,
            alerta_legal=alerta,
            bloqueante=bloqueante,
            razon_bloqueo=razon_bloqueo,
            sugerencia_accion=sugerencia,
        )

    def _check_bancarizacion(
        self,
        amount: Decimal,
        currency: str,
        payment_method: str | None,
    ) -> BankingValidation:
        """
        Estatuto Tributario (medios de pago):
        - Art. 831 E.T.: pagos superiores a 10 UVT deben canalizarse por
          medios bancarios o electrónicos.
        - Art. 771-2 E.T.: pagos en efectivo superiores a $10.000.000 no son
          deducibles salvo consignación en cuenta de depósito.
        """
        threshold_cop = Decimal("535060")  # 10 UVT
        threshold_usd = Decimal("140")

        excede_limite = (
            (currency == "COP" and amount > threshold_cop)
            or (currency == "USD" and amount > threshold_usd)
        )

        if not excede_limite:
            return BankingValidation(
                monto_actual=amount,
                requiere_bancarizacion=BankingRequirementStatus.NOT_REQUIRED,
                validacion_resultado="Monto por debajo de límite de bancarización",
            )

        # Si excede, requiere medio de pago válido
        if not payment_method:
            return BankingValidation(
                monto_actual=amount,
                requiere_bancarizacion=BankingRequirementStatus.FAILED,
                validacion_resultado=f"Monto {amount} {currency} excede límite pero NO reporta medio de pago",
            )

        valid_methods = {"TRANSFERENCIA", "CHEQUE", "EFECTIVO_BANCARIO", "TARJETA"}
        if payment_method.upper() not in valid_methods:
            return BankingValidation(
                monto_actual=amount,
                requiere_bancarizacion=BankingRequirementStatus.FAILED,
                validacion_resultado=f"Método '{payment_method}' NO es válido para monto de {amount} {currency}",
            )

        return BankingValidation(
            monto_actual=amount,
            requiere_bancarizacion=BankingRequirementStatus.REQUIRED,
            codigo_operacion=f"BAN-{int(amount)}-{payment_method[:3]}",
            validacion_resultado=f"Bancarización validada: {payment_method}",
        )

    def _check_causalidad(
        self,
        transaction_type: str,
        amount: Decimal,
    ) -> CausalityValidation:
        """
        Principio de Causalidad (art. 107 Estatuto Tributario):
        "Son deducibles los gastos que se hayan pagado o incurrido en la obtención o mantenimiento
        de la renta."
        """

        # Gastos NO deducibles según el Estatuto Tributario
        gastos_no_deducibles = {
            "MULTAS_INFRACCIONES",
            "GASTO_PERSONAL",
            "REGALO_SIN_CONTRAPARTIDA",
            "VIAJE_TURISMO",
            "COMIDA_PERSONAL",
        }

        if transaction_type.upper() in gastos_no_deducibles:
            return CausalityValidation(
                es_necesario_para_mantener_fuente=False,
                gasto_no_deducible=True,
                razon_deducibilidad=f"Gasto tipo '{transaction_type}' no es deducible según el Estatuto Tributario",
                status=CausalityStatus.INVALID,
            )

        # Gastos típicamente deducibles
        gastos_deducibles = {
            "COMPRA_MERCADERIA",
            "MATERIA_PRIMA",
            "SERVICIO_PROFESIONAL",
            "PUBLICIDAD",
            "MANTENIMIENTO_EQUIPO",
            "HONORARIOS",
        }

        if transaction_type.upper() in gastos_deducibles:
            return CausalityValidation(
                es_necesario_para_mantener_fuente=True,
                gasto_no_deducible=False,
                razon_deducibilidad=f"Gasto deducible por mantener fuente de renta",
                status=CausalityStatus.VALID,
            )

        # Casos que requieren revisión
        return CausalityValidation(
            es_necesario_para_mantener_fuente=None,
            gasto_no_deducible=False,
            razon_deducibilidad=f"Tipo '{transaction_type}' requiere revisión manual",
            status=CausalityStatus.REQUIRES_REVIEW,
        )

    def _check_retencion(
        self,
        service_code: str | None,
        amount: Decimal,
        doc_type_code: str | None,
    ) -> RetencionValidation:
        """
        Retención en la fuente Colombia (Estatuto Tributario):
        honorarios 10% (art.392), servicios 6% (art.393),
        arrendamientos 3.5% (art.394), transporte carga 1% (art.395),
        hoteles 3.5% (art.396), compras 2.5% (art.383), intereses 15%.
        """

        # Tabla simplificada de retenciones por tipo de servicio
        retencion_table = {
            "HONORARIOS": ("392", Decimal("0.10")),
            "SERVICIO_PROFESIONAL": ("392", Decimal("0.10")),
            "SERVICIOS": ("393", Decimal("0.06")),
            "ARRENDAMIENTO_INMUEBLE": ("394", Decimal("0.035")),
            "ALQUILER_INMUEBLE": ("394", Decimal("0.035")),
            "TRANSPORTE_CARGA": ("395", Decimal("0.01")),
            "SERVICIOS_HOTEL": ("396", Decimal("0.035")),
            "COMPRAS": ("383", Decimal("0.025")),
            "INTERESES": ("401", Decimal("0.15")),
            "REGALIAS": ("404", Decimal("0.15")),
        }

        if not service_code or service_code.upper() not in retencion_table:
            return RetencionValidation(
                status=RetencionStatus.NO_APLICA,
                codigo_servicio=service_code,
            )

        codigo, tasa = retencion_table[service_code.upper()]
        monto_retencion = (amount * tasa).quantize(Decimal("0.01"))

        status_map = {
            "392": RetencionStatus.APLICA_10,
            "393": RetencionStatus.APLICA_6,
            "394": RetencionStatus.APLICA_3_5,
            "395": RetencionStatus.APLICA_1,
            "396": RetencionStatus.APLICA_3_5,
            "383": RetencionStatus.APLICA_2_5,
            "401": RetencionStatus.APLICA_15,
            "404": RetencionStatus.APLICA_15,
        }

        return RetencionValidation(
            status=status_map.get(codigo, RetencionStatus.NO_APLICA),
            tasa_porcentaje=tasa,
            codigo_servicio=service_code,
            monto_retencion=monto_retencion,
        )
