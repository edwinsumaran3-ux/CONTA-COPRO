from datetime import date
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field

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
    model_config = ConfigDict(extra="allow")
    product_code: str = ""
    description: str = ""
    unit: str = "UND"
    quantity: Decimal = Decimal("0.00")
    unit_price: Decimal = Decimal("0.00")
    line_subtotal: Decimal = Decimal("0.00")
    account_code: str | None = None
    account_name: str | None = None
    cost_center: str | None = None
    inventory_tracked: bool = False
    warehouse_id: str | None = None
    taxable: bool = True
    tax_rate: Decimal = Field(default=Decimal("19.00"), ge=0, le=100)
    tax_category: str = "GRAVADO"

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
    customer_name: str | None = None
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
    revenue_account: str = "4135"
    payment_method: str = "CREDIT"
    payment_account_code: str | None = None
    audit_metadata: dict | None = None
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
    issue_date: date | None = None
    entry_date: date | None = None
    due_date: date | None = None
    subtotal: Decimal
    iva: Decimal
    total: Decimal
    items: list[dict] = Field(default_factory=list)
    line_items: list[InvoiceLineItemRequest] = Field(default_factory=list)
    account_lines: list[dict] = Field(default_factory=list)
    accounts_to_upsert: list[dict] = Field(default_factory=list)
    cost_centers_to_upsert: list[dict] = Field(default_factory=list)
    rete_fuente_amount: Decimal = Decimal("0.00")
    rete_iva_amount: Decimal = Decimal("0.00")
    rete_ica_amount: Decimal = Decimal("0.00")
    payment_type: str = Field(default="CONTADO", pattern="^(CONTADO|CREDITO)$")
    cash_account: str | None = Field(default=None, pattern=r"^11\d{4,10}$")
    currency: str = "COP"
    exchange_rate: Decimal | None = None
    expense_account: str = "143505"
    cost_center: str | None = None
    audit_metadata: dict | None = None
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
    diagnostics: dict | None = None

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
    status: str = "POSTED"
    dian_status: str | None = None
    account_code: str | None = None
    account_name: str | None = None
    cost_center: str | None = None
    lines: list[dict] = Field(default_factory=list)
    # F2 reinforced fields
    asiento_num: str | None = None
    tasa_cambio: str = "1.0000"
    estado_asiento: str = "VALIDADO"
    validar_status: str = "OK"
    tipo_asiento_id: int = 1

class ReportQuery(BaseModel):
    year: int
    month: int | None = None
    company_id: str | None = None
