"""Guardia experta de validacion contable - Colombia.

Valida asientos y documentos antes de su registro contra reglas
tributarias colombianas: partida doble, centro de costos, causalidad,
verificacion de NIT (RUE$ DIAN) y reglas de modificacion/anulacion
(Nota Credito electronica DIAN).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from src.ai.expert_system_prompt import SYSTEM_ROLE_PROMPT, VALIDATION_FILTER_PROMPT
from src.application.dto.expert_accounting import ValidationCheck, ValidationReport
from src.application.services.colombia_realtime_verifier import (
    DianDocumentReference,
    ColombiaRealtimeResult,
    compute_nit_check_digit,
    normalize_document_status,
    normalize_text,
)
from src.domain.exceptions import ExpertValidationException


INSUFFICIENT_JUSTIFICATIONS = {"ERROR", "ERRROR", "CAMBIO", "MODIFICAR", "ANULAR", "MAL", "CORREGIR"}

# Codigos de motivo de Nota Credito electronica DIAN (Resolucion 000042):
#   1 Anulacion | 2 Anulacion por error en el documento |
#   3 Anulacion por error en los elementos a facturar |
#   4 Rebaja o descuento parcial o total | 5 Ajuste de precio | 6 Otros
CREDIT_NOTE_REASON_CODES = {
    "ERROR_NIT": "2",
    "ERROR_DESCRIPCION_MONTOS": "3",
    "DEVOLUCION": "4",
    "AJUSTE_PRECIO": "5",
    "OTROS": "6",
}


class ExpertAccountingGuard:
    """Guardia de validacion previa al registro de asientos automaticos."""

    def __init__(self, dian_verifier=None, *, dian_enabled: bool = True, block_on_unavailable: bool = False) -> None:
        self.system_prompt = SYSTEM_ROLE_PROMPT
        self.validation_prompt = VALIDATION_FILTER_PROMPT
        self.dian_verifier = dian_verifier
        self.dian_enabled = dian_enabled
        self.block_on_unavailable = block_on_unavailable

    def validate_before_save(self, payload: dict) -> ValidationReport:
        lines = payload.get("lines") or []

        total_debit = sum(Decimal(str(line.get("debit", "0"))) for line in lines)
        total_credit = sum(Decimal(str(line.get("credit", "0"))) for line in lines)
        is_double_entry_ok = total_debit == total_credit

        # En el PUC las clases de gasto/costo son 5, 6 y 7.
        expense_lines = [
            line for line in lines
            if str(line.get("account_code", "")).startswith(("5", "6", "7"))
            and Decimal(str(line.get("debit", "0"))) > 0
        ]
        has_cost_center_for_expenses = all(bool(line.get("cost_center")) for line in expense_lines)

        source_module = str(payload.get("source_module", "")).upper()
        supplier_nit = payload.get("supplier_nit")
        customer_nit = payload.get("customer_nit")
        partner_nit = supplier_nit or customer_nit or self._first_line_partner_nit(lines)
        has_partner_doc = bool(partner_nit)

        is_purchase_or_sale = source_module in {"PURCHASING", "BILLING", "SALES_IA", "SALES"}
        deductible_or_supported = (not is_purchase_or_sale) or has_partner_doc

        checks = [
            ValidationCheck(
                code="DOUBLE_ENTRY",
                passed=is_double_entry_ok,
                detail=f"Debe={total_debit} Haber={total_credit}",
            ),
            ValidationCheck(
                code="EXPENSE_COST_CENTER",
                passed=has_cost_center_for_expenses,
                detail="Lineas de gasto/costo con centro de costos" if has_cost_center_for_expenses else "Falta centro de costos en lineas de gasto/costo",
            ),
            ValidationCheck(
                code="CAUSALITY_SUPPORT",
                passed=deductible_or_supported,
                detail="Documento con contraparte identificada" if deductible_or_supported else "Falta NIT/identificacion de contraparte para sustento tributario (causalidad)",
            ),
        ]
        checks.extend(self._dian_checks(payload, is_purchase_or_sale=is_purchase_or_sale, partner_nit=partner_nit))

        blocking = [check.detail for check in checks if not check.passed]
        return ValidationReport(accepted=not blocking, checks=checks, blocking_reasons=blocking)

    def enforce_or_raise(self, payload: dict) -> None:
        report = self.validate_before_save(payload)
        if report.accepted:
            return

        message = "Validacion experta bloqueada: " + " | ".join(report.blocking_reasons)
        raise ExpertValidationException(message=message, checks=[check.model_dump() for check in report.checks])

    def validar_modificacion_asiento(
        self,
        datos_viejos: dict,
        datos_nuevos: dict,
        justificacion: str,
        *,
        motivo: str | None = None,
        periodo_declarado: bool = False,
        usuario: str | None = None,
    ) -> dict:
        """Evalua si una modificacion/anulacion es viable segun la normativa
        colombiana. La DIAN no permite anulacion directa de documentos
        electronicos ya transmitidos: la correccion se realiza mediante
        Nota Credito electronica (tipo 03) referenciando el documento.
        """
        issue_date = self._coerce_date(datos_viejos.get("issue_date") or datos_viejos.get("fecha"))
        old_total = self._coerce_money(datos_viejos.get("total") or datos_viejos.get("total_amount"))
        new_total = self._coerce_money(datos_nuevos.get("total") or datos_nuevos.get("total_amount") or old_total)
        old_nit = str(datos_viejos.get("partner_nit") or datos_viejos.get("customer_nit") or datos_viejos.get("supplier_nit") or "")
        new_nit = str(datos_nuevos.get("partner_nit") or datos_nuevos.get("customer_nit") or datos_nuevos.get("supplier_nit") or old_nit)

        alerts: list[str] = []
        blocking_reasons: list[str] = []
        checks: list[ValidationCheck] = []

        # Ventana operativa: mientras el periodo no este declarado ante la
        # DIAN (declaraciones de IVA/renta presentadas), se permite correccion
        # directa; despues solo procede Nota Credito.
        deadline = self._last_day_of_month(issue_date)
        in_direct_correction_window = date.today() <= deadline and not periodo_declarado
        checks.append(
            ValidationCheck(
                code="DIAN_CORRECTION_WINDOW",
                passed=in_direct_correction_window,
                detail=f"Correccion directa permitida hasta {deadline.isoformat()} (periodo no declarado): {'EN_PLAZO' if in_direct_correction_window else 'REQUIERE_NOTA_CREDITO'}",
            )
        )
        if not in_direct_correction_window:
            alerts.append("Periodo tributario declarado ante la DIAN: se requiere Nota Credito electronica para corregir.")

        justification_ok = self._is_justification_sufficient(justificacion, motivo)
        checks.append(
            ValidationCheck(
                code="JUSTIFICATION_SUFFICIENT",
                passed=justification_ok,
                detail="Justificacion suficiente para auditoria" if justification_ok else "Justificacion insuficiente para auditoria. Especifique el motivo legal.",
            )
        )
        if not justification_ok:
            blocking_reasons.append("Justificacion insuficiente para auditoria. Especifique el motivo legal.")

        if old_total != new_total:
            alerts.append("El cambio de monto afecta el IVA declarado. Se registrara mediante Nota Credito/Debito electronica.")

        old_taxable = self._coerce_money(datos_viejos.get("taxable_amount") or "0.00")
        new_taxable = self._coerce_money(datos_nuevos.get("taxable_amount") or old_taxable)
        old_tax = self._coerce_money(datos_viejos.get("tax_amount") or "0.00")
        new_tax = self._coerce_money(datos_nuevos.get("tax_amount") or old_tax)

        motivo_upper = (motivo or "").upper()

        if motivo_upper.startswith("ERROR_NIT") and old_nit == new_nit:
            blocking_reasons.append("El motivo seleccionado es ERROR_NIT, pero no se detecta cambio de NIT/identificacion.")

        if motivo_upper.startswith("ERROR_DESCRIPCION_MONTOS") and old_total == new_total and old_taxable == new_taxable and old_tax == new_tax:
            blocking_reasons.append("El motivo indica error en descripcion o montos, pero no se detectan cambios economicos.")

        if motivo_upper.startswith("DEVOLUCION") and new_total >= old_total:
            blocking_reasons.append("Para devolucion total/parcial, el monto nuevo debe ser menor al monto original.")

        if old_nit and new_nit and old_nit != new_nit:
            validation_payload = {"source_module": "BILLING", "customer_nit": new_nit}
            dian_checks = self._dian_checks(validation_payload, is_purchase_or_sale=True, partner_nit=new_nit)
            checks.extend(dian_checks)
            for check in dian_checks:
                if not check.passed:
                    blocking_reasons.append(check.detail)

        credit_note_draft = None
        if periodo_declarado or not in_direct_correction_window:
            blocking_reasons.append("Periodo tributario declarado: se bloquea modificacion directa y se genera borrador de Nota Credito.")
            credit_note_draft = self._build_credit_note_draft(datos_viejos, datos_nuevos, motivo, justificacion)

        accepted = not blocking_reasons
        return {
            "accepted": accepted,
            "usuario": usuario,
            "motivo": motivo,
            "correction_deadline": deadline.isoformat(),
            "correction_status": "EN_PLAZO" if in_direct_correction_window else "REQUIERE_NOTA_CREDITO",
            "alerts": alerts,
            "checks": [check.model_dump() for check in checks],
            "blocking_reasons": blocking_reasons,
            "credit_note_draft": credit_note_draft,
        }

    def _dian_checks(self, payload: dict, *, is_purchase_or_sale: bool, partner_nit: str | None) -> list[ValidationCheck]:
        """Verificacion de NIT colombiano: digito de verificacion (mod 11
        DIAN) y consulta RUE$ DIAN en tiempo real cuando esta configurada.
        """
        if not self.dian_enabled or not is_purchase_or_sale:
            return []

        if not partner_nit:
            return [
                ValidationCheck(
                    code="DIAN_NIT_PRESENT",
                    passed=False,
                    detail="Falta NIT/identificacion para verificacion DIAN/RUES en tiempo real",
                )
            ]

        clean_nit = "".join(ch for ch in str(partner_nit) if ch.isdigit())
        if not clean_nit or len(clean_nit) < 6 or len(clean_nit) > 15:
            return [
                ValidationCheck(
                    code="DIAN_NIT_FORMAT",
                    passed=False,
                    detail="NIT invalido para verificacion DIAN: longitud fuera de rango (6-15 digitos)",
                )
            ]

        expected_dv = compute_nit_check_digit(clean_nit)
        provided_dv = payload.get("nit_check_digit") or payload.get("digito_verificacion")
        if provided_dv is not None and expected_dv is not None and int(provided_dv) != expected_dv:
            return [
                ValidationCheck(
                    code="DIAN_NIT_CHECK_DIGIT",
                    passed=False,
                    detail=f"Digito de verificacion del NIT invalido: esperado {expected_dv}, recibido {provided_dv}",
                )
            ]

        validation = self._get_dian_validation(payload, clean_nit)
        status = normalize_text(validation.get("taxpayer_status") or validation.get("estado"))
        regime = normalize_text(validation.get("tax_regime") or validation.get("regimen"))
        document_status = normalize_document_status(
            validation.get("document_status") or validation.get("estado_documento") or validation.get("estadoDocumento")
        )
        source = str(validation.get("source") or "payload")
        unavailable = source in {"not_configured", "unavailable"} and not status and not regime and not document_status

        unavailable_passed = not unavailable or not self.block_on_unavailable
        checks = [
            ValidationCheck(
                code="DIAN_REALTIME_AVAILABLE",
                passed=unavailable_passed,
                detail=(
                    f"Verificacion DIAN/RUES fuente={source}"
                    if unavailable_passed
                    else "DIAN/RUES no disponible/configurado para verificacion obligatoria"
                ),
            )
        ]

        if status:
            invalid_statuses = {"CANCELADA", "CANCELADO", "INACTIVA", "INACTIVO", "DISUELTA", "LIQUIDADA"}
            checks.append(
                ValidationCheck(
                    code="DIAN_NIT_ACTIVE",
                    passed=status not in invalid_statuses,
                    detail=f"NIT {clean_nit} estado RUE$ DIAN={status}",
                )
            )

        condition = normalize_text(
            validation.get("taxpayer_condition")
            or validation.get("condicion")
            or validation.get("condicionDomicilio")
        )
        if condition:
            checks.append(
                ValidationCheck(
                    code="DIAN_NIT_HABIDO",
                    passed="NO HABIDO" not in condition,
                    detail=f"NIT {clean_nit} condicion DIAN={condition}",
                )
            )

        if regime:
            checks.append(
                ValidationCheck(
                    code="DIAN_TAX_REGIME",
                    passed=True,
                    detail=f"NIT {clean_nit} regimen/responsabilidad={regime}",
                )
            )

        if document_status:
            invalid_document_statuses = {"ANULADO", "ANULADA", "RECHAZADO", "NO EXISTE", "NO AUTORIZADO"}
            checks.append(
                ValidationCheck(
                    code="DIAN_DOCUMENT_ACTIVE",
                    passed=document_status not in invalid_document_statuses,
                    detail=f"Documento electronico estado DIAN={document_status}",
                )
            )

        return checks

    def _get_dian_validation(self, payload: dict, partner_nit: str) -> dict:
        provided = payload.get("dian_validation")
        if provided:
            if isinstance(provided, ColombiaRealtimeResult):
                return provided.as_dict()
            if isinstance(provided, dict):
                return provided

        if not self.dian_verifier:
            return {"nit": partner_nit, "source": "not_configured", "warnings": ["Verificador DIAN/RUES no configurado."]}

        document = DianDocumentReference.from_payload(payload)
        result = self.dian_verifier.verify(partner_nit, document)
        return result.as_dict() if isinstance(result, ColombiaRealtimeResult) else dict(result)

    @staticmethod
    def _first_line_partner_nit(lines: list[dict]) -> str | None:
        for line in lines:
            partner_nit = line.get("partner_nit") or line.get("partner_nit")
            if partner_nit:
                return partner_nit
        return None

    @staticmethod
    def _coerce_date(value) -> date:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if value:
            return date.fromisoformat(str(value)[:10])
        return date.today()

    @staticmethod
    def _coerce_money(value) -> Decimal:
        return Decimal(str(value or "0.00")).quantize(Decimal("0.01"))

    @staticmethod
    def _last_day_of_month(issue_date: date) -> date:
        year = issue_date.year + (1 if issue_date.month == 12 else 0)
        month = 1 if issue_date.month == 12 else issue_date.month + 1
        first_next = date(year, month, 1)
        return first_next - timedelta(days=1)

    @staticmethod
    def _is_justification_sufficient(justificacion: str, motivo: str | None) -> bool:
        normalized = normalize_text(justificacion) or ""
        if len(normalized) < 20:
            return False
        if normalized in INSUFFICIENT_JUSTIFICATIONS:
            return False
        if motivo and (normalize_text(motivo) or "") not in normalized and len(normalized.split()) < 8:
            return False
        return True

    @staticmethod
    def _build_credit_note_draft(datos_viejos: dict, datos_nuevos: dict, motivo: str | None, justificacion: str) -> dict:
        series = datos_viejos.get("series") or datos_viejos.get("serie") or "SETP"
        number = datos_viejos.get("number") or datos_viejos.get("numero")
        total = datos_nuevos.get("total") or datos_nuevos.get("total_amount") or datos_viejos.get("total") or datos_viejos.get("total_amount")
        motivo_upper = (motivo or "").upper()
        reason_code = next((code for prefix, code in CREDIT_NOTE_REASON_CODES.items() if motivo_upper.startswith(prefix)), "6")
        return {
            "document_type": "03",  # Nota Credito electronica DIAN
            "affected_document_type": datos_viejos.get("document_type", "01"),
            "affected_series": series,
            "affected_number": number,
            "reason_code": reason_code,
            "reason": motivo or "Correccion con periodo declarado ante la DIAN",
            "total_amount": str(total or "0.00"),
            "currency": datos_viejos.get("currency", "COP"),
            "justification": justificacion,
            "status": "DRAFT_PENDING_SIGNATURE",
        }


def validar_modificacion_asiento(datos_viejos, datos_nuevos, justificacion):
    return ExpertAccountingGuard().validar_modificacion_asiento(datos_viejos, datos_nuevos, justificacion)