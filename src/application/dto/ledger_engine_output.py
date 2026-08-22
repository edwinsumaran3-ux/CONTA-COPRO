"""DTOs del Ledger Engine y de las rutas de contabilidad (Colombia).

Contrato canonico del Ledger Engine:
  HeaderModel + AccountingLogicModel + ComplianceCheckModel + ActionRequiredModel
  -> LedgerEngineOutput (build_ledger_engine_output)

Los modelos incluyen campos de compatibilidad (aliases) para consumidores
legacy que usaban las versiones anteriores de este archivo.
"""
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Modelos de peticion/respuesta de las rutas de contabilidad
# ---------------------------------------------------------------------------
class JournalLineRequest(BaseModel):
    account_code: str = Field(min_length=1, max_length=20)
    account_name: str | None = None
    debit: Decimal = Decimal("0.00")
    credit: Decimal = Decimal("0.00")
    cost_center: str | None = None
    project_code: str | None = None
    partner_nit: str | None = None
    document_type: str | None = None
    document_series: str | None = None
    document_number: str | None = None


class InvoiceLineItemRequest(BaseModel):
    product_code: str = ""
    description: str = ""
    unit: str = "UND"
    quantity: Decimal = Decimal("0.00")
    unit_price: Decimal = Decimal("0.00")
    line_subtotal: Decimal = Decimal("0.00")


class PurchaseLineItemRequest(BaseModel):
    # Campos base del item/documento
    product_code: str = ""
    code: str = ""
    description: str = ""
    unit: str = "UND"
    quantity: Decimal = Decimal("0.00")
    unit_price: Decimal = Decimal("0.00")
    line_subtotal: Decimal = Decimal("0.00")

    # Clasificacion contable inteligente
    account_code: str = ""
    account_name: str = ""
    cost_center: str | None = None
    tax_treatment: str | None = None
    ai_reason: str | None = None
    ai_confidence: Decimal | None = None
    requires_review: bool = False


class PurchaseAccountLineRequest(BaseModel):
    account_code: str = Field(min_length=1, max_length=20)
    account_name: str | None = None
    cost_center: str | None = None
    debit: Decimal = Decimal("0.00")
    credit: Decimal = Decimal("0.00")
    line_type: str = "EXPENSE_OR_ASSET"
    tax_treatment: str | None = None


class PurchaseAccountUpsertRequest(BaseModel):
    accountCode: str | None = None
    accountName: str | None = None
    accountClass: str | None = None
    nature: str | None = None
    taxTreatment: str | None = None
    requiresReview: bool = False

    # Versiones snake_case por compatibilidad backend
    account_code: str | None = None
    account_name: str | None = None
    account_class: str | None = None
    tax_treatment: str | None = None
    requires_review: bool = False


class PurchaseCostCenterUpsertRequest(BaseModel):
    code: str
    name: str | None = None
    source: str | None = None


class PurchaseAuditMetadataRequest(BaseModel):
    source: str | None = None
    engine: str | None = None
    supplierName: str | None = None
    issueDate: str | None = None
    warnings: list[str] = Field(default_factory=list)

    # Versiones snake_case por compatibilidad backend
    supplier_name: str | None = None
    issue_date: str | None = None


class JournalPostRequest(BaseModel):
    tenant_id: str
    company_id: str | None = None
    year: int
    month: int
    entry_date: date | None = None
    description: str
    source_module: str = "ACCOUNTING"
    source_id: str | None = None
    currency: str = "COP"
    lines: list[JournalLineRequest] = Field(min_length=2)
    user_id: str | None = None
    trace_id: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None


class InvoicePostRequest(BaseModel):
    tenant_id: str
    company_id: str | None = None
    year: int
    month: int
    invoice_id: str
    customer_nit: str | None = None
    doc_type: str = "01"
    serie: str
    number: str
    entry_date: date | None = None
    due_date: date | None = None
    subtotal: Decimal
    iva: Decimal
    total: Decimal
    line_items: list[InvoiceLineItemRequest] = Field(default_factory=list)
    currency: str = "COP"
    exchange_rate: Decimal | None = None
    rete_fuente_amount: Decimal = Decimal("0.00")
    rete_iva_amount: Decimal = Decimal("0.00")
    rete_ica_amount: Decimal = Decimal("0.00")
    cost_center: str | None = None
    xml_raw: str | None = None
    xml_hash: str | None = None
    dian_validation: dict | None = None
    user_id: str | None = None
    trace_id: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None


class PurchasePostRequest(BaseModel):
    tenant_id: str
    company_id: str | None = None
    year: int
    month: int
    purchase_id: str
    supplier_nit: str | None = None
    supplier_name: str | None = None
    doc_type: str = "01"
    serie: str
    number: str
    entry_date: date | None = None
    issue_date: date | None = None
    due_date: date | None = None
    subtotal: Decimal
    iva: Decimal
    total: Decimal

    # Compatibilidad con version anterior
    line_items: list[PurchaseLineItemRequest] = Field(default_factory=list)

    # Nuevo payload inteligente desde PurchaseFormEnterprise
    items: list[PurchaseLineItemRequest] = Field(default_factory=list)
    account_lines: list[PurchaseAccountLineRequest] = Field(default_factory=list)
    accounts_to_upsert: list[PurchaseAccountUpsertRequest] = Field(default_factory=list)
    cost_centers_to_upsert: list[PurchaseCostCenterUpsertRequest] = Field(default_factory=list)
    audit_metadata: PurchaseAuditMetadataRequest | None = None

    rete_fuente_amount: Decimal = Decimal("0.00")
    rete_iva_amount: Decimal = Decimal("0.00")
    rete_ica_amount: Decimal = Decimal("0.00")
    currency: str = "COP"
    exchange_rate: Decimal | None = None
    expense_account: str = "143505"
    cost_center: str | None = None
    dian_validation: dict | None = None
    user_id: str | None = None
    trace_id: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None


class JournalEntryResponse(BaseModel):
    id: str
    row_hash: str
    previous_hash: str
    total_debit: str
    total_credit: str


class JournalEntryListItem(BaseModel):
    id: str
    entry_date: str
    period: str
    description: str
    source_module: str
    currency: str
    total_debit: str
    total_credit: str
    row_hash: str
    previous_hash: str
    dian_status: str = "PENDING"


class ReportQuery(BaseModel):
    year: int
    month: int | None = None
    company_id: str | None = None


# ---------------------------------------------------------------------------
# Ledger Engine: modelos canonicos (contrato del orquestador)
# ---------------------------------------------------------------------------
class HeaderModel(BaseModel):
    operacion_id: str = ""
    modulo: str = ""
    tipo_transaccion: str = ""
    moneda: str = "COP"
    entidad: str = "INTERNO"
    metadata: dict[str, Any] = Field(default_factory=dict)


class LineaAsientoModel(BaseModel):
    """Linea de asiento contable (PUC Colombia)."""
    cuenta: str = ""
    debe: Decimal = Decimal("0.00")
    haber: Decimal = Decimal("0.00")
    glosa: str = ""
    centro_costo: str | None = None

    # Compatibilidad con nombres en ingles
    account_code: str | None = None
    account_name: str | None = None
    debit: Decimal = Decimal("0.00")
    credit: Decimal = Decimal("0.00")
    cost_center: str | None = None


class AccountingLogicModel(BaseModel):
    """Logica contable generada por Unit A (clasificacion)."""
    asiento_diario: list[LineaAsientoModel] = Field(default_factory=list)
    asiento_destino: list[dict[str, Any]] = Field(default_factory=list)
    retension_honorarios: Decimal | None = None
    validaciones_puc: list[str] = Field(default_factory=list)

    # Compatibilidad con consumidores legacy
    entries: list[dict[str, Any]] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)
    journal_lines: list[dict[str, Any]] = Field(default_factory=list)


class BancarizacionModel(BaseModel):
    """Validacion de bancarizacion (art. 831 E.T.)."""
    requerida: bool = False
    monto_actual: Decimal = Decimal("0.00")
    medio_pago_validado: bool = False

    # Compatibilidad con consumidores legacy
    aplica: bool = False
    obligado: bool = False
    monto_minimo_superado: bool = False
    medio_pago: str | None = None
    estado: str = "OK"
    observaciones: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ComplianceCheckModel(BaseModel):
    """Resultado de Unit B (cumplimiento legal/tributario)."""
    bancarizacion_requerida: bool = False
    bancarizacion_validada: BancarizacionModel | None = None
    causalidad_cumplida: bool = True
    rete_fuente_aplica: bool = False
    rete_fuente_tasa: Decimal = Decimal("0.00")
    rete_fuente_monto: Decimal = Decimal("0.00")
    alerta_legal: str = "Ninguna. Cumple normativa."
    bloqueante: bool = False

    # Compatibilidad con consumidores legacy
    checks: list[dict[str, Any]] = Field(default_factory=list)
    status: str = "OK"
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class ActionRequiredModel(BaseModel):
    """Acciones requeridas tras el procesamiento."""
    actions: list[str] = Field(default_factory=list)
    requires_review: bool = False
    requires_approval: bool = False
    notificar_tesoreria: str | None = None
    registro_dian_listo: bool = False
    generar_carta_descargo: bool = False
    requerimiento_tipo: str | None = None
    fecha_vencimiento_respuesta: str | None = None


class LedgerEngineOutput(BaseModel):
    """Salida completa del Ledger Engine."""
    header: HeaderModel = Field(default_factory=HeaderModel)
    accounting: AccountingLogicModel = Field(default_factory=AccountingLogicModel)
    compliance: ComplianceCheckModel = Field(default_factory=ComplianceCheckModel)
    action_required: ActionRequiredModel = Field(default_factory=ActionRequiredModel)
    bloquea_persistencia: bool = False
    razon_bloqueo: str | None = None

    # Aliases de compatibilidad con consumidores legacy
    accounting_logic: AccountingLogicModel = Field(default_factory=AccountingLogicModel)
    compliance_check: ComplianceCheckModel = Field(default_factory=ComplianceCheckModel)


def build_ledger_engine_output(
    *,
    operacion_id: str = "",
    tipo_documento: str = "",
    entidad: str = "INTERNO",
    accounting: AccountingLogicModel | None = None,
    compliance: ComplianceCheckModel | None = None,
    action_required: ActionRequiredModel | None = None,
    **kwargs: Any,
) -> LedgerEngineOutput:
    """Constructor canonico del output del Ledger Engine."""
    return LedgerEngineOutput(
        header=HeaderModel(
            operacion_id=operacion_id,
            tipo_transaccion=tipo_documento,
            entidad=entidad,
        ),
        accounting=accounting or AccountingLogicModel(),
        compliance=compliance or ComplianceCheckModel(),
        action_required=action_required or ActionRequiredModel(),
        **kwargs,
    )


# ---------------------------------------------------------------------------
# Modelos auxiliares de cumplimiento (compatibilidad)
# ---------------------------------------------------------------------------
class RetencionModel(BaseModel):
    aplica: bool = False
    porcentaje: float | None = None
    monto: float | None = None
    estado: str = "NO_APLICA"
    observaciones: list[str] = Field(default_factory=list)


class ReteIvaModel(BaseModel):
    aplica: bool = False
    porcentaje: float | None = None
    monto: float | None = None
    estado: str = "NO_APLICA"
    observaciones: list[str] = Field(default_factory=list)


class DianValidationModel(BaseModel):
    validado: bool = False
    estado: str = "PENDIENTE"
    cud_status: str | None = None
    observaciones: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class TaxTreatmentModel(BaseModel):
    tratamiento: str = ""
    iva_credito_fiscal: bool = False
    gasto_deducible: bool = False
    requiere_revision: bool = False
    fundamento: str | None = None
    observaciones: list[str] = Field(default_factory=list)


class ComplianceRuleModel(BaseModel):
    codigo: str = ""
    descripcion: str = ""
    estado: str = "OK"
    bloqueante: bool = False
    observaciones: list[str] = Field(default_factory=list)


class RiskModel(BaseModel):
    nivel: str = "BAJO"
    razones: list[str] = Field(default_factory=list)
    score: float = 0.0


# Aliases legacy (nombres antiguos del archivo)
LedgerEngineHeader = HeaderModel
LedgerEngineAccountingLogic = AccountingLogicModel
LedgerEngineComplianceCheck = ComplianceCheckModel
LedgerEngineActionRequired = ActionRequiredModel