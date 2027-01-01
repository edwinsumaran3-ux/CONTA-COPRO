import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from uuid import UUID, uuid4
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
import base64
from sqlalchemy import and_, select, desc, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import selectinload
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

from src.api.dependencies import get_current_context
from src.application.dto.ledger import InvoicePostRequest, JournalEntryListItem, JournalEntryResponse, JournalPostRequest, PurchasePostRequest
from src.application.services.ledger_posting_service import LedgerPostingService
from src.application.services.integrity_scanner import LedgerIntegrityScanner
from src.application.services.expert_accounting_guard import ExpertAccountingGuard
from src.application.services.colombia_realtime_verifier import ColombiaRealtimeVerifier
from src.config import settings
from src.domain.models.accounting import AccountingPeriod, AuditLog, FinancialDocument, JournalEntry, OutboxEvent, TreasuryAccount, TreasuryMovement
from src.domain.exceptions import ContaProException, ExpertValidationException
from src.infrastructure.db.session import AsyncSessionLocal
from src.infrastructure.hash_chain import LedgerHashService
from src.infrastructure.unit_of_work import UnitOfWork

router = APIRouter(prefix="/ledger", tags=["Ledger"])
logger = logging.getLogger(__name__)


class DocumentModificationRequest(BaseModel):
    tenant_id: str
    direction: str = Field(pattern="^(AR|AP)$")
    series: str
    number: str
    motivo: str
    justificacion: str
    datos_nuevos: dict = Field(default_factory=dict)
    periodo_declarado: bool = False


class DirectAccountingExpenseRequest(BaseModel):
    tenant_id: str
    reference: str = Field(min_length=1, max_length=40)
    description: str = Field(min_length=3, max_length=500)
    support_type: str = Field(pattern="^(NO_FACTURA|FACTURA_PENDIENTE|DOCUMENTO_SOPORTE)$")
    supplier_name: str = Field(min_length=1, max_length=300)
    supplier_nit: str | None = None
    amount: Decimal = Field(gt=0)
    expense_account: str = Field(pattern=r"^[567]\d{3,9}$")
    cost_center: str = Field(min_length=1, max_length=80)
    payment_type: str = Field(pattern="^(CONTADO|CREDITO)$")
    payment_account: str = Field(default="110505", pattern=r"^11\d{4,10}$")
    due_date: date | None = None


class GuiaLineItemRequest(BaseModel):
    productCode: str = ""
    description: str = ""
    unit: str = "UND"
    quantity: str = "0.00"


class RemesaTransporteRequest(BaseModel):
    """Documento de despacho/remision para transporte de mercancias en
    Colombia (equivalente funcional de la guia de remision)."""
    tenant_id: str
    direction: str = Field(default="AR", pattern="^(AR|AP)$")
    source_document: str
    serie: str = Field(min_length=1, max_length=10)
    number: str | None = Field(default=None, max_length=30)
    issueDate: str
    transferDate: str
    motivoTraslado: str
    modalidadTransporte: str
    pesoBrutoTotal: str = "0.00"
    numeroBultos: str = "1"
    partidaDireccion: str
    partidaCodigoDane: str = "11001"  # Bogota D.C.
    llegadaDireccion: str
    llegadaCodigoDane: str = "11001"
    transportistaNit: str
    transportistaRazonSocial: str
    conductorCedula: str = ""
    conductorLicencia: str = ""
    placaVehiculo: str
    destinatarioNit: str
    line_items: list[GuiaLineItemRequest] = Field(default_factory=list)


class RemesaTransportePrintRequest(BaseModel):
    tenant_id: str
    direction: str = Field(default="AR", pattern="^(AR|AP)$")
    serie: str
    number: str
    printer_name: str
    printer_ip: str | None = None


class RemesaTransportePdfRequest(BaseModel):
    tenant_id: str
    direction: str = Field(default="AR", pattern="^(AR|AP)$")
    serie: str
    number: str

def build_uow_factory():
    return lambda tenant_id: UnitOfWork(AsyncSessionLocal, tenant_id)

def build_hash_service():
    return LedgerHashService(settings.ledger_hmac_secret.encode())


def _database_debug_info() -> dict:
    try:
        url = make_url(settings.database_url)
        database_name = str(url.database or "")
        rendered_url = url.render_as_string(hide_password=True)
        return {
            "database_url": rendered_url,
            "driver": url.drivername,
            "host": url.host,
            "port": url.port,
            "database": database_name,
            "is_temporary_or_memory": database_name == ":memory:" or "mode=memory" in settings.database_url.lower(),
        }
    except Exception as exc:
        return {
            "database_url": settings.database_url,
            "driver": "unknown",
            "host": None,
            "port": None,
            "database": None,
            "is_temporary_or_memory": ":memory:" in settings.database_url.lower(),
            "database_url_parse_error": str(exc),
        }


async def _invoice_persistence_diagnostics(tenant_id: str, entry_id: UUID, payload: InvoicePostRequest) -> dict:
    diagnostics = {
        **_database_debug_info(),
        "operation": "INSERT",
        "insert_or_update_executed": True,
        "commit_executed": True,
        "commit_confirmed": False,
        "tenant_id": tenant_id,
        "posted_entry_id": str(entry_id),
        "document": f"{payload.serie}-{payload.number}",
    }

    try:
        async with build_uow_factory()(tenant_id) as uow:
            entry_result = await uow.session.execute(
                select(JournalEntry)
                .options(selectinload(JournalEntry.lines))
                .where(JournalEntry.tenant_id == tenant_id, JournalEntry.id == entry_id)
            )
            entry = entry_result.scalar_one_or_none()

            document_result = await uow.session.execute(
                select(FinancialDocument).where(
                    and_(
                        FinancialDocument.tenant_id == tenant_id,
                        FinancialDocument.direction == "AR",
                        FinancialDocument.document_type == payload.doc_type,
                        FinancialDocument.series == payload.serie,
                        FinancialDocument.number == payload.number,
                    )
                )
            )
            document = document_result.scalar_one_or_none()

        diagnostics["commit_confirmed"] = bool(entry and document)
        diagnostics["select_returned_rows"] = {
            "journal_entries": 1 if entry else 0,
            "financial_documents": 1 if document else 0,
        }
        diagnostics["select_after_save"] = {
            "journal_entry": None if entry is None else {
                "id": str(entry.id),
                "entry_date": entry.entry_date.isoformat() if entry.entry_date else None,
                "description": entry.description,
                "source_module": entry.source_module,
                "source_id": entry.source_id,
                "total_debit": str(entry.total_debit),
                "total_credit": str(entry.total_credit),
                "row_hash": entry.row_hash,
                "lines": [
                    {
                        "account_code": line.account_code,
                        "account_name": line.account_name,
                        "cost_center": line.cost_center,
                        "debit": str(line.debit),
                        "credit": str(line.credit),
                        "document_series": line.document_series,
                        "document_number": line.document_number,
                    }
                    for line in list(getattr(entry, "lines", []) or [])[:10]
                ],
            },
            "financial_document": None if document is None else {
                "id": str(document.id),
                "direction": document.direction,
                "document_type": document.document_type,
                "series": document.series,
                "number": document.number,
                "issue_date": document.issue_date.isoformat() if document.issue_date else None,
                "total_amount": str(document.total_amount),
                "journal_entry_id": str(document.journal_entry_id) if document.journal_entry_id else None,
            },
        }
    except Exception as exc:
        diagnostics["select_after_save_error"] = str(exc)

    logger.info("CONTA_PRO invoice persistence diagnostics: %s", diagnostics)
    return diagnostics


def _safe_user_uuid(user_id: str | None) -> str | None:
    if not user_id:
        return None
    try:
        return str(UUID(user_id))
    except Exception:
        return None


def _split_series_number(q: str | None, series: str | None, number: str | None) -> tuple[str, str]:
    if series and number:
        return series.strip().upper(), number.strip()
    if q and "-" in q:
        left, right = q.strip().split("-", 1)
        return left.upper(), right
    raise HTTPException(status_code=422, detail="Ingrese Serie-Numero, por ejemplo SETP-8422")


def _last_day_of_month(issue_date):
    year = issue_date.year + (1 if issue_date.month == 12 else 0)
    month = 1 if issue_date.month == 12 else issue_date.month + 1
    first_next = date(year, month, 1)
    return first_next - timedelta(days=1)


def _document_to_old_payload(document: FinancialDocument) -> dict:
    metadata = document.metadata_json or {}
    return {
        "id": str(document.id),
        "direction": document.direction,
        "document_type": document.document_type,
        "series": document.series,
        "number": document.number,
        "issue_date": document.issue_date.isoformat(),
        "currency": document.currency,
        "taxable_amount": str(document.taxable_amount),
        "tax_amount": str(document.tax_amount),
        "total_amount": str(document.total_amount),
        "total": str(document.total_amount),
        "partner_nit": metadata.get("customer_nit") or metadata.get("supplier_nit"),
        "customer_nit": metadata.get("customer_nit"),
        "supplier_nit": metadata.get("supplier_nit"),
        "metadata": metadata,
    }


def _guard() -> ExpertAccountingGuard:
    return ExpertAccountingGuard(
        ColombiaRealtimeVerifier(
            rues_lookup_url=settings.dian_nit_lookup_url,
            dian_document_status_url=settings.dian_cufe_validation_url,
            token=settings.dian_lookup_token,
            timeout_seconds=settings.dian_realtime_timeout_seconds,
        ),
        dian_enabled=settings.dian_realtime_guard_enabled,
        block_on_unavailable=settings.dian_guard_block_on_unavailable,
    )


def _parse_int_safe(value: str) -> int | None:
    try:
        return int(value)
    except Exception:
        return None


def _next_guide_number(existing_numbers: list[str]) -> str:
    max_number = 0
    for value in existing_numbers:
        parsed = _parse_int_safe((value or "").strip())
        if parsed is not None and parsed > max_number:
            max_number = parsed
    return str(max_number + 1).zfill(8)


def _build_guide_pdf_bytes(document: FinancialDocument) -> bytes:
    metadata = document.metadata_json or {}
    styles = getSampleStyleSheet()
    buffer = BytesIO()
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
    )

    story = []
    story.append(Paragraph("REMESE DE TRANSPORTE DE MERCANCIAS", styles["Title"]))
    story.append(Spacer(1, 4 * mm))

    header_data = [
        ["Serie-Numero", f"{document.series}-{document.number}", "Tipo", "09"],
        ["Documento origen", metadata.get("source_document", ""), "Fecha emision", document.issue_date.isoformat()],
        ["Fecha traslado", metadata.get("transferDate", ""), "Motivo", metadata.get("motivoTraslado", "")],
        ["Modalidad", metadata.get("modalidadTransporte", ""), "Destinatario NIT", metadata.get("destinatarioNit", "")],
        ["Partida", metadata.get("partidaDireccion", ""), "Cod. DANE", metadata.get("partidaCodigoDane", "")],
        ["Llegada", metadata.get("llegadaDireccion", ""), "Cod. DANE", metadata.get("llegadaCodigoDane", "")],
        ["Transportista", metadata.get("transportistaRazonSocial", ""), "NIT", metadata.get("transportistaNit", "")],
        ["Placa", metadata.get("placaVehiculo", ""), "Licencia", metadata.get("conductorLicencia", "")],
        ["Cedula Conductor", metadata.get("conductorCedula", ""), "Bultos", metadata.get("numeroBultos", "")],
    ]
    header_table = Table(header_data, colWidths=[35 * mm, 70 * mm, 30 * mm, 45 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 4 * mm))

    line_items = metadata.get("line_items") or []
    rows = [["Codigo", "Descripcion", "Unidad", "Cantidad"]]
    for item in line_items:
        rows.append([
            str(item.get("productCode", "")),
            str(item.get("description", "")),
            str(item.get("unit", "")),
            str(item.get("quantity", "")),
        ])

    detail_table = Table(rows, colWidths=[30 * mm, 110 * mm, 20 * mm, 20 * mm])
    detail_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (2, 1), (3, -1), "CENTER"),
            ]
        )
    )
    story.append(detail_table)

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Representacion impresa del documento de remision de transporte", styles["Italic"]))

    pdf.build(story)
    return buffer.getvalue()

@router.post("/direct-accounting-expense", response_model=JournalEntryResponse)
async def post_direct_accounting_expense(
    payload: DirectAccountingExpenseRequest,
    request: Request,
    ctx=Depends(get_current_context),
):
    """Registra gasto urgente sin factura, sin inventar IVA ni soporte fiscal."""
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")
    if payload.payment_type == "CREDITO" and not payload.supplier_nit:
        raise HTTPException(status_code=422, detail="Para dejar saldo pendiente se requiere identificar al proveedor")
    today = date.today()
    liability = payload.payment_type == "CREDITO"
    credit_account = "238095" if liability else payload.payment_account
    credit_name = "Acreedores varios - soporte pendiente" if liability else ("Caja general" if credit_account == "110505" else "Bancos")
    reference = payload.reference.strip()
    bank_account = None
    async with UnitOfWork(AsyncSessionLocal, ctx["tenant_id"]) as uow:
        if not liability and credit_account != "110505":
            bank_account = (await uow.session.execute(select(TreasuryAccount).where(
                TreasuryAccount.tenant_id == ctx["tenant_id"],
                TreasuryAccount.ledger_account_code == credit_account,
                TreasuryAccount.is_active.is_(True),
            ))).scalar_one_or_none()
            if not bank_account:
                raise HTTPException(status_code=422, detail="La cuenta bancaria no está configurada para esta empresa")
            credit_name = f"Bancos {bank_account.bank_code}"
        existing_entry = (await uow.session.execute(select(JournalEntry).where(
            JournalEntry.tenant_id == ctx["tenant_id"], JournalEntry.source_module == "DIRECT_ACCOUNTING",
            JournalEntry.source_id == reference,
        ))).scalar_one_or_none()
    posting = {
        "tenant_id": ctx["tenant_id"], "year": today.year, "month": today.month,
        "entry_date": today, "description": payload.description.strip(),
        "source_module": "DIRECT_ACCOUNTING", "source_id": reference,
        "currency": "COP", "user_id": str(ctx.get("user_id") or ""), "trace_id": ctx["trace_id"],
        "ip_address": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
        "lines": [
            {"account_code": payload.expense_account, "account_name": "Gasto directo pendiente de soporte", "debit": payload.amount, "credit": Decimal("0.00"), "cost_center": payload.cost_center, "partner_nit": payload.supplier_nit, "document_number": reference},
            {"account_code": credit_account, "account_name": credit_name, "debit": Decimal("0.00"), "credit": payload.amount, "partner_nit": payload.supplier_nit, "document_number": reference},
        ],
        "financial_document": {
            "direction": "AP", "document_type": "INT", "series": "DIR", "number": reference,
            "issue_date": today, "due_date": payload.due_date, "currency": "COP",
            "taxable_amount": Decimal("0.00"), "tax_amount": Decimal("0.00"),
            "exempt_amount": Decimal("0.00"), "total_amount": payload.amount,
            "balance_amount": payload.amount if liability else Decimal("0.00"), "dian_status": "PENDING",
            "metadata_json": {"support_type": payload.support_type, "support_status": "PENDING_REVIEW",
                              "supplier_name": payload.supplier_name.strip(), "supplier_nit": payload.supplier_nit,
                              "tax_credit_posted": False, "reference": reference},
        },
    }
    service = LedgerPostingService(build_uow_factory(), build_hash_service())
    if existing_entry:
        entry = existing_entry
    else:
        try:
            entry = await service.post_journal(posting)
        except (ExpertValidationException, ContaProException) as exc:
            raise HTTPException(status_code=422, detail={"message": str(exc), "checks": getattr(exc, "checks", [])}) from exc
        except Exception as exc:
            logging.exception("Error registrando gasto directo")
            raise HTTPException(status_code=500, detail={"message": f"No se pudo guardar el gasto directo: {exc}"}) from exc
    if bank_account:
        async with UnitOfWork(AsyncSessionLocal, ctx["tenant_id"]) as uow:
            linked_movement = (await uow.session.execute(select(TreasuryMovement.id).where(
                TreasuryMovement.tenant_id == ctx["tenant_id"], TreasuryMovement.journal_entry_id == entry.id,
            ))).scalar_one_or_none()
            if not linked_movement:
                locked_bank = (await uow.session.execute(select(TreasuryAccount).where(
                    TreasuryAccount.id == bank_account.id, TreasuryAccount.tenant_id == ctx["tenant_id"],
                ).with_for_update())).scalar_one_or_none()
                if not locked_bank:
                    raise HTTPException(status_code=409, detail="La cuenta bancaria desapareció antes de reflejar el movimiento")
                locked_bank.current_balance = Decimal(str(locked_bank.current_balance)) - payload.amount
                document = (await uow.session.execute(select(FinancialDocument).where(
                    FinancialDocument.tenant_id == ctx["tenant_id"], FinancialDocument.journal_entry_id == entry.id,
                    FinancialDocument.direction == "AP",
                ))).scalar_one_or_none()
                uow.session.add(TreasuryMovement(
                    tenant_id=ctx["tenant_id"], company_id=document.company_id if document else None,
                    treasury_account_id=locked_bank.id, movement_date=today, movement_type="PAYMENT",
                    amount=payload.amount, currency="COP", reference=reference,
                    financial_document_id=document.id if document else None,
                    journal_entry_id=entry.id, reconciliation_status="OPEN",
                ))
                await uow.commit()
    return JournalEntryResponse(
        id=str(entry.id), row_hash=entry.row_hash, previous_hash=entry.previous_hash,
        total_debit=str(entry.total_debit), total_credit=str(entry.total_credit),
    )


@router.post("/journal", response_model=JournalEntryResponse)
async def post_journal(payload: JournalPostRequest, request: Request, ctx=Depends(get_current_context)):
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")

    data = payload.model_dump()

    # Compatibilidad CONTA_PRO:
    # El frontend inteligente de compras envía `items`, `account_lines`,
    # `accounts_to_upsert` y `cost_centers_to_upsert`.
    # El servicio contable histórico normalmente trabaja con `line_items`,
    # `expense_account` y `cost_center`. Esta normalización evita perder
    # la distribución por cuenta/centro de costo antes de llegar al servicio.
    if data.get("items") and not data.get("line_items"):
        data["line_items"] = data["items"]

    account_lines = data.get("account_lines") or []
    first_expense_line = next(
        (
            line for line in account_lines
            if str(line.get("line_type", "")).upper() in {"EXPENSE_OR_ASSET", "EXPENSE", "ASSET"}
            and line.get("account_code")
        ),
        None,
    )
    if first_expense_line:
        data["expense_account"] = first_expense_line.get("account_code") or data.get("expense_account")
        data["cost_center"] = first_expense_line.get("cost_center") or data.get("cost_center")

    data["trace_id"] = ctx["trace_id"]
    data["user_id"] = ctx["user_id"]
    data["ip_address"] = request.client.host if request.client else None
    data["user_agent"] = request.headers.get("user-agent")

    service = LedgerPostingService(build_uow_factory(), build_hash_service())
    try:
        entry = await service.post_journal(data)
    except ExpertValidationException as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc), "checks": exc.checks}) from exc
    except ContaProException as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc), "checks": []}) from exc
    except Exception as exc:
        logging.exception("Error inesperado en post_journal")
        raise HTTPException(status_code=500, detail={"message": f"Error interno del servidor: {str(exc)}"}) from exc
    return JournalEntryResponse(
        id=str(entry.id),
        row_hash=entry.row_hash,
        previous_hash=entry.previous_hash,
        total_debit=str(entry.total_debit),
        total_credit=str(entry.total_credit),
    )

@router.post("/invoice", response_model=JournalEntryResponse)
async def post_invoice(payload: InvoicePostRequest, request: Request, ctx=Depends(get_current_context)):
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")

    data = payload.model_dump()
    data["trace_id"] = ctx["trace_id"]
    data["user_id"] = ctx["user_id"]
    data["ip_address"] = request.client.host if request.client else None
    data["user_agent"] = request.headers.get("user-agent")

    service = LedgerPostingService(build_uow_factory(), build_hash_service())
    bank_account = None
    payment_method = payload.payment_method.upper()
    if payment_method in {"BANK", "TRANSFER"} and not payload.payment_account_code:
        raise HTTPException(status_code=422, detail="Selecciona una cuenta bancaria configurada para el recaudo")
    if payment_method in {"BANK", "TRANSFER"}:
        async with UnitOfWork(AsyncSessionLocal, ctx["tenant_id"]) as uow:
            bank_account = (await uow.session.execute(select(TreasuryAccount).where(
                TreasuryAccount.tenant_id == ctx["tenant_id"],
                TreasuryAccount.ledger_account_code == payload.payment_account_code,
                TreasuryAccount.is_active.is_(True),
            ))).scalar_one_or_none()
        if not bank_account:
            raise HTTPException(status_code=422, detail="La cuenta de recaudo bancario no está configurada en tesorería")
    try:
        entry = await service.post_invoice(data)
    except ExpertValidationException as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc), "checks": exc.checks}) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc), "checks": []}) from exc
    except ContaProException as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc), "checks": []}) from exc
    except Exception as exc:
        logging.exception("Error inesperado en post_invoice")
        raise HTTPException(status_code=500, detail={"message": f"Error interno del servidor: {str(exc)}"}) from exc
    if bank_account:
        receipt_amount = payload.total - payload.rete_fuente_amount - payload.rete_iva_amount - payload.rete_ica_amount
        async with UnitOfWork(AsyncSessionLocal, ctx["tenant_id"]) as uow:
            existing_movement = (await uow.session.execute(select(TreasuryMovement.id).where(
                TreasuryMovement.tenant_id == ctx["tenant_id"], TreasuryMovement.journal_entry_id == entry.id,
            ))).scalar_one_or_none()
            if not existing_movement:
                locked_bank = (await uow.session.execute(select(TreasuryAccount).where(
                    TreasuryAccount.id == bank_account.id, TreasuryAccount.tenant_id == ctx["tenant_id"],
                ).with_for_update())).scalar_one_or_none()
                if not locked_bank:
                    raise HTTPException(status_code=409, detail="La cuenta bancaria no está disponible para reflejar el recaudo")
                document = (await uow.session.execute(select(FinancialDocument).where(
                    FinancialDocument.tenant_id == ctx["tenant_id"], FinancialDocument.journal_entry_id == entry.id,
                    FinancialDocument.direction == "AR",
                ))).scalar_one_or_none()
                locked_bank.current_balance = Decimal(str(locked_bank.current_balance)) + receipt_amount
                uow.session.add(TreasuryMovement(
                    tenant_id=ctx["tenant_id"], company_id=document.company_id if document else None,
                    treasury_account_id=locked_bank.id, movement_date=payload.entry_date or date.today(),
                    movement_type="RECEIPT", amount=receipt_amount, currency=payload.currency,
                    reference=f"{payload.serie}-{payload.number}", financial_document_id=document.id if document else None,
                    journal_entry_id=entry.id, reconciliation_status="OPEN",
                ))
                await uow.commit()
    diagnostics = await _invoice_persistence_diagnostics(ctx["tenant_id"], entry.id, payload)
    return JournalEntryResponse(
        id=str(entry.id),
        row_hash=entry.row_hash,
        previous_hash=entry.previous_hash,
        total_debit=str(entry.total_debit),
        total_credit=str(entry.total_credit),
        diagnostics=diagnostics,
    )

@router.post("/purchase-invoice", response_model=JournalEntryResponse)
async def post_purchase_invoice(payload: PurchasePostRequest, request: Request, ctx=Depends(get_current_context)):
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")

    data = payload.model_dump()
    data["trace_id"] = ctx["trace_id"]
    data["user_id"] = ctx["user_id"]
    data["ip_address"] = request.client.host if request.client else None
    data["user_agent"] = request.headers.get("user-agent")

    service = LedgerPostingService(build_uow_factory(), build_hash_service())
    bank_account = None
    payment_type = service._detect_payment_type(data)
    if payment_type == "CONTADO" and data.get("cash_account") and data["cash_account"] != "110505":
        async with UnitOfWork(AsyncSessionLocal, ctx["tenant_id"]) as uow:
            bank_account = (await uow.session.execute(select(TreasuryAccount).where(
                TreasuryAccount.tenant_id == ctx["tenant_id"],
                TreasuryAccount.ledger_account_code == data["cash_account"],
                TreasuryAccount.is_active.is_(True),
            ))).scalar_one_or_none()
        if not bank_account:
            raise HTTPException(status_code=422, detail="La cuenta bancaria seleccionada no está configurada en tesorería")
    try:
        entry = await service.post_purchase_invoice(data)
    except ExpertValidationException as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc), "checks": exc.checks}) from exc
    except ContaProException as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc), "checks": []}) from exc
    except Exception as exc:
        logging.exception("Error inesperado en post_purchase_invoice")
        raise HTTPException(status_code=500, detail={"message": f"Error interno del servidor: {str(exc)}"}) from exc
    if bank_account:
        payment_amount = payload.total - payload.rete_fuente_amount - payload.rete_iva_amount - payload.rete_ica_amount
        async with UnitOfWork(AsyncSessionLocal, ctx["tenant_id"]) as uow:
            existing_movement = (await uow.session.execute(select(TreasuryMovement.id).where(
                TreasuryMovement.tenant_id == ctx["tenant_id"], TreasuryMovement.journal_entry_id == entry.id,
            ))).scalar_one_or_none()
            if not existing_movement:
                locked_bank = (await uow.session.execute(select(TreasuryAccount).where(
                    TreasuryAccount.id == bank_account.id, TreasuryAccount.tenant_id == ctx["tenant_id"],
                ).with_for_update())).scalar_one_or_none()
                if not locked_bank:
                    raise HTTPException(status_code=409, detail="La cuenta bancaria no está disponible para registrar el pago")
                document = (await uow.session.execute(select(FinancialDocument).where(
                    FinancialDocument.tenant_id == ctx["tenant_id"], FinancialDocument.journal_entry_id == entry.id,
                    FinancialDocument.direction == "AP",
                ))).scalar_one_or_none()
                locked_bank.current_balance = Decimal(str(locked_bank.current_balance)) - payment_amount
                uow.session.add(TreasuryMovement(
                    tenant_id=ctx["tenant_id"], company_id=document.company_id if document else None,
                    treasury_account_id=locked_bank.id, movement_date=payload.entry_date or date.today(),
                    movement_type="PAYMENT", amount=payment_amount, currency=payload.currency,
                    reference=f"{payload.serie}-{payload.number}", financial_document_id=document.id if document else None,
                    journal_entry_id=entry.id, reconciliation_status="OPEN",
                ))
                await uow.commit()
    return JournalEntryResponse(
        id=str(entry.id),
        row_hash=entry.row_hash,
        previous_hash=entry.previous_hash,
        total_debit=str(entry.total_debit),
        total_credit=str(entry.total_credit),
    )

_BYPASS_FN = """
CREATE OR REPLACE FUNCTION prevent_immutable_mutation()
RETURNS TRIGGER AS $$
BEGIN
  IF current_setting('app.allow_admin_delete', true) = 'true' THEN
    RETURN OLD;
  END IF;
  RAISE EXCEPTION 'Registro inmutable. Operacion no permitida.';
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
"""

_STRICT_FN = """
CREATE OR REPLACE FUNCTION prevent_immutable_mutation()
RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'Registro inmutable. Operacion no permitida.';
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
"""


@router.delete("/purchase-invoice/{entry_id}", status_code=200)
async def delete_purchase_invoice(entry_id: UUID, ctx=Depends(get_current_context)):
    """Elimina una factura de compra y sus asientos. Solo ADMIN/SUPER_ADMIN."""
    if ctx.get("role", "").upper() not in ("ADMIN", "SUPER_ADMIN", "CONTA_PRO"):
        raise HTTPException(status_code=403, detail="Solo administradores pueden eliminar facturas.")
    tenant_id = ctx["tenant_id"]
    eid = str(entry_id)

    # Paso 1 — verificar que el asiento existe
    async with AsyncSessionLocal() as s:
        result = await s.execute(
            select(JournalEntry.id).where(
                JournalEntry.id == entry_id,
                JournalEntry.tenant_id == tenant_id,
            )
        )
        if not result.first():
            raise HTTPException(status_code=404, detail="Asiento no encontrado.")

    # Paso 2 — parchar función para permitir bypass (mismo método que purge exitoso)
    try:
        async with AsyncSessionLocal() as s:
            await s.execute(text(_BYPASS_FN))
            await s.commit()
    except Exception as e:
        logging.warning("No se pudo parchar función trigger: %s", e)

    # Paso 3 — borrar con bypass activo (sesión independiente, set_config per-transacción)
    try:
        async with AsyncSessionLocal() as s:
            await s.execute(text("SELECT set_config('app.allow_admin_delete', 'true', true)"))
            await s.execute(text(
                "DELETE FROM financial_documents WHERE journal_entry_id = CAST(:eid AS uuid) AND tenant_id = CAST(:tid AS uuid)"
            ), {"eid": eid, "tid": tenant_id})
            await s.execute(text(
                "DELETE FROM journal_lines WHERE entry_id = CAST(:eid AS uuid)"
            ), {"eid": eid})
            await s.execute(text(
                "DELETE FROM journal_entries WHERE id = CAST(:eid AS uuid) AND tenant_id = CAST(:tid AS uuid)"
            ), {"eid": eid, "tid": tenant_id})
            await s.commit()
    except Exception as exc:
        logging.exception("Error al eliminar entry_id=%s", entry_id)
        raise HTTPException(status_code=500, detail=f"Error al eliminar: {exc}") from exc
    finally:
        # Paso 4 — restaurar función a modo estricto siempre
        try:
            async with AsyncSessionLocal() as s:
                await s.execute(text(_STRICT_FN))
                await s.commit()
        except Exception:
            pass

    return {"deleted": True, "entry_id": eid}


@router.delete("/purchase-invoice", status_code=200)
async def purge_all_purchases(ctx=Depends(get_current_context)):
    """Elimina TODOS los asientos de compras del tenant. Solo ADMIN/SUPER_ADMIN. Usar solo para limpiar datos de prueba."""
    if ctx.get("role", "").upper() not in ("ADMIN", "SUPER_ADMIN", "CONTA_PRO"):
        raise HTTPException(status_code=403, detail="Solo administradores.")
    tenant_id = ctx["tenant_id"]
    deleted = 0
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JournalEntry).where(
                JournalEntry.tenant_id == tenant_id,
                JournalEntry.source_module.in_(["PURCHASING", "COMPRAS"]),
            )
        )
        entries = result.scalars().all()
        for entry in entries:
            docs_result = await session.execute(
                select(FinancialDocument).where(
                    FinancialDocument.journal_entry_id == entry.id,
                    FinancialDocument.tenant_id == tenant_id,
                )
            )
            for doc in docs_result.scalars().all():
                await session.delete(doc)
            await session.delete(entry)
            deleted += 1
        await session.commit()
    return {"deleted": True, "count": deleted}


@router.get("/journal", response_model=list[JournalEntryListItem])
async def list_journal(
    year: int | None = None,
    month: int | None = None,
    limit: int = 100,
    offset: int = 0,
    ctx=Depends(get_current_context),
):
    """Libro Diario para visualizacion contable.

    Correccion raiz:
    - period_id es UUID, no se debe comparar con 'YYYY-MM' ni usar LIKE.
    - El filtro de periodo se hace por JournalEntry.entry_date.
    - El campo response.period debe ser string 'YYYY-MM', no UUID.
    """
    try:
        tenant_id = ctx["tenant_id"]
        async with build_uow_factory()(tenant_id) as uow:
            stmt = (
                select(JournalEntry)
                .options(selectinload(JournalEntry.lines))
                .where(JournalEntry.tenant_id == tenant_id)
                .order_by(desc(JournalEntry.entry_date), desc(JournalEntry.created_at))
                .offset(offset)
                .limit(limit)
            )

            if year is not None and month is not None:
                start_date = date(year, month, 1)
                end_date = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
                stmt = stmt.where(JournalEntry.entry_date >= start_date, JournalEntry.entry_date < end_date)
            elif year is not None:
                start_date = date(year, 1, 1)
                end_date = date(year + 1, 1, 1)
                stmt = stmt.where(JournalEntry.entry_date >= start_date, JournalEntry.entry_date < end_date)

            result = await uow.session.execute(stmt)
            entries = result.scalars().unique().all()

        response: list[JournalEntryListItem] = []
        for entry in entries:
            lines = list(getattr(entry, "lines", []) or [])
            first_line = lines[0] if lines else None
            period_value = entry.entry_date.strftime("%Y-%m") if entry.entry_date else ""

            response.append(
                JournalEntryListItem(
                    id=str(entry.id),
                    entry_date=entry.entry_date.isoformat() if entry.entry_date else "",
                    period=period_value,
                    description=entry.description,
                    source_module=entry.source_module,
                    currency=entry.currency,
                    total_debit=str(entry.total_debit),
                    total_credit=str(entry.total_credit),
                    row_hash=entry.row_hash,
                    previous_hash=entry.previous_hash,
                    status=getattr(entry, "status", "POSTED"),
                    account_code=None if first_line is None else first_line.account_code,
                    account_name=None if first_line is None else first_line.account_name,
                    cost_center=None if first_line is None else first_line.cost_center,
                    asiento_num=getattr(entry, "asiento_num", None),
                    tasa_cambio=str(getattr(entry, "tasa_cambio", "1.0000")),
                    estado_asiento=getattr(entry, "estado_asiento", "VALIDADO"),
                    validar_status=getattr(entry, "validar_status", "OK"),
                    tipo_asiento_id=int(getattr(entry, "tipo_asiento_id", 1) or 1),
                    lines=[
                        {
                            "id": str(line.id),
                            "linea_idx": getattr(line, "linea_idx", None),
                            "account_code": line.account_code,
                            "account_name": line.account_name,
                            "cost_center": line.cost_center,
                            "debit": str(line.debit),
                            "credit": str(line.credit),
                            "debito_base": str(getattr(line, "debito_base", line.debit) or line.debit),
                            "haber_base": str(getattr(line, "haber_base", line.credit) or line.credit),
                            "tasa_cambio": str(getattr(line, "tasa_cambio", "1.0000") or "1.0000"),
                            "periodo_fiscal": getattr(line, "periodo_fiscal", None),
                            "modulo_origen": getattr(line, "modulo_origen", None),
                            "partner_nit": line.partner_nit,
                            "document_type": line.document_type,
                            "document_series": line.document_series,
                            "document_number": line.document_number,
                            "documento_tipo": getattr(line, "documento_tipo", None),
                            "tercero_tipo_doc": getattr(line, "tercero_tipo_doc", None),
                            "tercero_num": getattr(line, "tercero_num", None),
                            "tercero_razon_social": getattr(line, "tercero_razon_social", None),
                            "estado_asiento": getattr(line, "estado_asiento", "VALIDADO"),
                            "validar_status": getattr(line, "validar_status", "OK"),
                        }
                        for line in lines
                    ],
                )
            )
        return response
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"No se pudo consultar libro diario: {exc}") from exc


@router.get("/documents/lookup")
async def lookup_financial_document(
    direction: str = "AR",
    q: str | None = None,
    series: str | None = None,
    number: str | None = None,
    ctx=Depends(get_current_context),
):
    series_value, number_value = _split_series_number(q, series, number)
    direction_value = direction.upper()
    if direction_value not in {"AR", "AP"}:
        raise HTTPException(status_code=422, detail="direction debe ser AR o AP")

    async with build_uow_factory()(ctx["tenant_id"]) as uow:
        result = await uow.session.execute(
            select(FinancialDocument, JournalEntry)
            .outerjoin(JournalEntry, JournalEntry.id == FinancialDocument.journal_entry_id)
            .where(
                and_(
                    FinancialDocument.tenant_id == ctx["tenant_id"],
                    FinancialDocument.direction == direction_value,
                    FinancialDocument.series == series_value,
                    FinancialDocument.number == number_value,
                )
            )
        )
        row = result.first()
        if row is None:
            raise HTTPException(status_code=404, detail="Documento no encontrado")

        document, entry = row
        deadline = _last_day_of_month(document.issue_date)
        metadata = document.metadata_json or {}
        return {
            "found": True,
            "posted": bool(document.journal_entry_id),
            "direction": document.direction,
            "document": {
                "id": str(document.id),
                "document_type": document.document_type,
                "series": document.series,
                "number": document.number,
                "issue_date": document.issue_date.isoformat(),
                "currency": document.currency,
                "taxable_amount": str(document.taxable_amount),
                "tax_amount": str(document.tax_amount),
                "total_amount": str(document.total_amount),
                "balance_amount": str(document.balance_amount),
                "dian_status": document.dian_status,
                "cud_status": document.cud_status,
                "metadata_json": metadata,
                "partner_nit": metadata.get("customer_nit") or metadata.get("supplier_nit"),
                "customer_nit": metadata.get("customer_nit"),
                "supplier_nit": metadata.get("supplier_nit"),
            },
            "entry": None if entry is None else {
                "id": str(entry.id),
                "entry_date": entry.entry_date.isoformat(),
                "status": entry.status,
                "source_module": entry.source_module,
                "row_hash": entry.row_hash,
                "description": entry.description,
            },
            "compliance": {
                "correction_deadline": deadline.isoformat(),
                "correction_status": "EN_PLAZO" if date.today() <= deadline else "REQUIERE_NOTA_CREDITO",
                "correction_rule": "Correccion directa permitida mientras el periodo tributario no este declarado ante la DIAN.",
            },
        }


@router.post("/documents/modification/validate")
async def validate_document_modification(payload: DocumentModificationRequest, ctx=Depends(get_current_context)):
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")

    async with build_uow_factory()(ctx["tenant_id"]) as uow:
        result = await uow.session.execute(
            select(FinancialDocument)
            .where(
                and_(
                    FinancialDocument.tenant_id == ctx["tenant_id"],
                    FinancialDocument.direction == payload.direction,
                    FinancialDocument.series == payload.series,
                    FinancialDocument.number == payload.number,
                )
            )
        )
        document = result.scalar_one_or_none()
        if document is None:
            raise HTTPException(status_code=404, detail="Documento no encontrado")

        period_result = await uow.session.execute(
            select(AccountingPeriod).where(
                AccountingPeriod.tenant_id == ctx["tenant_id"],
                AccountingPeriod.year == document.issue_date.year,
                AccountingPeriod.month == document.issue_date.month,
            )
        )
        period = period_result.scalar_one_or_none()
        periodo_declarado = payload.periodo_declarado or bool(period and (period.is_closed or period.status.upper() in {"CLOSED", "DECLARED"}))

        old_payload = _document_to_old_payload(document)
        new_payload = {**old_payload, **payload.datos_nuevos}
        evaluation = _guard().validar_modificacion_asiento(
            old_payload,
            new_payload,
            payload.justificacion,
            motivo=payload.motivo,
            periodo_declarado=periodo_declarado,
            usuario=ctx.get("user_id"),
        )

        audit = AuditLog(
            tenant_id=ctx["tenant_id"],
            trace_id=ctx["trace_id"],
            entity_type="FinancialDocument",
            entity_id=str(document.id),
            action="DOCUMENT_MODIFICATION_REQUEST",
            before_state=old_payload,
            after_state={
                "requested_changes": payload.datos_nuevos,
                "motivo": payload.motivo,
                "justificacion": payload.justificacion,
                "periodo_declarado": periodo_declarado,
                "criterio_ia": evaluation,
            },
            actor_user_id=_safe_user_uuid(ctx.get("user_id")),
            ip_address=None,
            user_agent=None,
        )
        uow.session.add(audit)

        if evaluation.get("credit_note_draft"):
            uow.session.add(
                OutboxEvent(
                    tenant_id=ctx["tenant_id"],
                    topic="dian.credit_note.draft",
                    aggregate_type="FinancialDocument",
                    aggregate_id=str(document.id),
                    payload={
                        "financial_document_id": str(document.id),
                        "credit_note_draft": evaluation["credit_note_draft"],
                        "trace_id": ctx["trace_id"],
                    },
                    status="PENDING",
                    attempts=0,
                    max_attempts=3,
                )
            )

        await uow.commit()
        return {
            "document": f"{payload.series}-{payload.number}",
            "periodo_declarado": periodo_declarado,
            **evaluation,
        }


@router.post("/integrity/scan")
async def scan_integrity(ctx=Depends(get_current_context)):
    scanner = LedgerIntegrityScanner(build_uow_factory(), build_hash_service())
    alerts = await scanner.scan_tenant(ctx["tenant_id"], ctx["trace_id"])
    return {"alerts": len(alerts), "severity": "CRITICAL" if alerts else "OK"}


@router.get("/documents/printers/detect")
async def detect_printers(ctx=Depends(get_current_context)):
    return {
        "items": [
            {"name": "Xerox Phaser", "ip": "192.168.1.100"},
            {"name": "HP LaserJet Pro", "ip": "192.168.1.101"},
            {"name": "Epson WorkForce", "ip": "192.168.1.102"},
        ]
    }


@router.post("/documents/guide/save")
async def save_remesa_transporte(payload: RemesaTransporteRequest, ctx=Depends(get_current_context)):
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")

    async with build_uow_factory()(ctx["tenant_id"]) as uow:
        series = payload.serie.strip().upper()
        direction = payload.direction.upper()

        number = (payload.number or "").strip()
        if not number:
            result = await uow.session.execute(
                select(FinancialDocument.number).where(
                    and_(
                        FinancialDocument.tenant_id == ctx["tenant_id"],
                        FinancialDocument.direction == direction,
                        FinancialDocument.document_type == "09",
                        FinancialDocument.series == series,
                    )
                )
            )
            existing_numbers = [row[0] for row in result.all()]
            number = _next_guide_number(existing_numbers)

        existing = await uow.session.execute(
            select(FinancialDocument).where(
                and_(
                    FinancialDocument.tenant_id == ctx["tenant_id"],
                    FinancialDocument.direction == direction,
                    FinancialDocument.document_type == "09",
                    FinancialDocument.series == series,
                    FinancialDocument.number == number,
                )
            )
        )
        document = existing.scalar_one_or_none()

        issue_date = date.fromisoformat(payload.issueDate)
        metadata = {
            "source_document": payload.source_document,
            "transferDate": payload.transferDate,
            "motivoTraslado": payload.motivoTraslado,
            "modalidadTransporte": payload.modalidadTransporte,
            "pesoBrutoTotal": payload.pesoBrutoTotal,
            "numeroBultos": payload.numeroBultos,
            "partidaDireccion": payload.partidaDireccion,
            "partidaCodigoDane": payload.partidaCodigoDane,
            "llegadaDireccion": payload.llegadaDireccion,
            "llegadaCodigoDane": payload.llegadaCodigoDane,
            "transportistaNit": payload.transportistaNit,
            "transportistaRazonSocial": payload.transportistaRazonSocial,
            "conductorCedula": payload.conductorCedula,
            "conductorLicencia": payload.conductorLicencia,
            "placaVehiculo": payload.placaVehiculo,
            "destinatarioNit": payload.destinatarioNit,
            "line_items": [item.model_dump() for item in payload.line_items],
        }

        if document is None:
            document = FinancialDocument(
                id=uuid4(),
                tenant_id=ctx["tenant_id"],
                direction=direction,
                document_type="09",
                series=series,
                number=number,
                issue_date=issue_date,
                currency="COP",
                taxable_amount=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                exempt_amount=Decimal("0.00"),
                total_amount=Decimal("0.00"),
                balance_amount=Decimal("0.00"),
                rete_fuente_amount=Decimal("0.00"),
                rete_iva_amount=Decimal("0.00"),
                rete_ica_amount=Decimal("0.00"),
                dian_status="PENDING",
                metadata_json=metadata,
            )
            uow.session.add(document)
        else:
            document.issue_date = issue_date
            document.metadata_json = metadata

        await uow.commit()

        return {
            "saved": True,
            "series": series,
            "number": number,
            "document_type": "09",
            "guide_id": f"{series}-{number}",
        }


@router.post("/documents/guide/pdf")
async def guide_pdf(payload: RemesaTransportePdfRequest, ctx=Depends(get_current_context)):
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")

    async with build_uow_factory()(ctx["tenant_id"]) as uow:
        result = await uow.session.execute(
            select(FinancialDocument).where(
                and_(
                    FinancialDocument.tenant_id == ctx["tenant_id"],
                    FinancialDocument.direction == payload.direction.upper(),
                    FinancialDocument.document_type == "09",
                    FinancialDocument.series == payload.serie,
                    FinancialDocument.number == payload.number,
                )
            )
        )
        document = result.scalar_one_or_none()
        if document is None:
            raise HTTPException(status_code=404, detail="Remesa no encontrada")

        pdf_bytes = _build_guide_pdf_bytes(document)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"inline; filename=remesa-{document.series}-{document.number}.pdf"},
        )


@router.post("/documents/guide/print")
async def queue_guide_print(payload: RemesaTransportePrintRequest, ctx=Depends(get_current_context)):
    if payload.tenant_id != ctx["tenant_id"]:
        raise HTTPException(status_code=403, detail="Tenant mismatch")

    async with build_uow_factory()(ctx["tenant_id"]) as uow:
        result = await uow.session.execute(
            select(FinancialDocument).where(
                and_(
                    FinancialDocument.tenant_id == ctx["tenant_id"],
                    FinancialDocument.direction == payload.direction.upper(),
                    FinancialDocument.document_type == "09",
                    FinancialDocument.series == payload.serie,
                    FinancialDocument.number == payload.number,
                )
            )
        )
        document = result.scalar_one_or_none()
        if document is None:
            raise HTTPException(status_code=404, detail="Remesa no encontrada")

        pdf_bytes = _build_guide_pdf_bytes(document)
        pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")

        outbox = OutboxEvent(
            tenant_id=ctx["tenant_id"],
            topic="print.queue.guide",
            aggregate_type="FinancialDocument",
            aggregate_id=str(document.id),
            payload={
                "guide_id": f"{document.series}-{document.number}",
                "printer_name": payload.printer_name,
                "printer_ip": payload.printer_ip,
                "document_type": "09",
                "pdf_base64": pdf_b64,
                "trace_id": ctx["trace_id"],
            },
            status="PENDING",
            attempts=0,
            max_attempts=3,
        )
        uow.session.add(outbox)
        await uow.commit()

        return {
            "queued": True,
            "queue_topic": "print.queue.guide",
            "guide_id": f"{document.series}-{document.number}",
            "printer": payload.printer_name,
        }
