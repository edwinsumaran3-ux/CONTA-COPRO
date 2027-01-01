from __future__ import annotations

from base64 import b64encode
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from src.api.dependencies import get_current_context
from src.application.services.books_service import BooksService
from src.application.services.financial_reporting_service import FinancialReportingService
from src.application.services.report_export_service import ReportExportService
from src.domain.models.accounting import DianSubmission, FinancialDocument, JournalEntry, JournalLine, TreasuryAccount, TreasuryMovement, WarehouseReceipt
from src.infrastructure.db.session import AsyncSessionLocal
from src.infrastructure.unit_of_work import UnitOfWork

router = APIRouter(prefix="/reports", tags=["Financial Reports"])
BOOK_PACKAGES: dict[str, dict] = {}


def reporting_service() -> FinancialReportingService:
    return FinancialReportingService(lambda tenant_id: UnitOfWork(AsyncSessionLocal, tenant_id))


def books_service() -> BooksService:
    return BooksService(lambda tenant_id: UnitOfWork(AsyncSessionLocal, tenant_id))


def export_service() -> ReportExportService:
    return ReportExportService()


class BooksGeneratePayload(BaseModel):
    year: int
    month: int


@router.get("/trial-balance")
async def trial_balance(year: int, month: int | None = None, company_id: str | None = None, ctx=Depends(get_current_context)):
    return await reporting_service().trial_balance(ctx["tenant_id"], year=year, month=month, company_id=company_id)


@router.get("/live-accounting-controls")
async def live_accounting_controls(
    year: int,
    month: int | None = None,
    company_id: str | None = None,
    ctx=Depends(get_current_context),
):
    """Consulta viva de saldos PUC, IVA/retenciones, bancos y partidas transitorias."""
    if month is not None and not 1 <= month <= 12:
        raise HTTPException(status_code=422, detail="month debe estar entre 1 y 12")
    start = date(year, month, 1) if month else date(year, 1, 1)
    end = date(year + (month == 12), 1, 1) if month == 12 else date(year, month + 1, 1) if month else date(year + 1, 1, 1)
    async with UnitOfWork(AsyncSessionLocal, ctx["tenant_id"]) as uow:
        line_query = (
            select(
                JournalLine.account_code,
                func.max(JournalLine.account_name).label("account_name"),
                func.coalesce(func.sum(JournalLine.debit), 0).label("debit"),
                func.coalesce(func.sum(JournalLine.credit), 0).label("credit"),
            )
            .join(JournalEntry, JournalEntry.id == JournalLine.entry_id)
            .where(
                JournalLine.tenant_id == ctx["tenant_id"],
                JournalEntry.tenant_id == ctx["tenant_id"],
                JournalEntry.entry_date >= start,
                JournalEntry.entry_date < end,
            )
            .group_by(JournalLine.account_code)
            .order_by(JournalLine.account_code)
        )
        if company_id:
            line_query = line_query.where(JournalEntry.company_id == company_id)
        account_rows = (await uow.session.execute(line_query)).all()
        accounts = [{
            "account_code": row.account_code, "account_name": row.account_name or "",
            "debit": str(row.debit), "credit": str(row.credit),
            "net_debit": str(row.debit - row.credit),
        } for row in account_rows]
        accounts_by_code: dict[str, dict] = {}
        for row in accounts:
            accounts_by_code[row["account_code"]] = row

        receipt_query = select(WarehouseReceipt).where(
            WarehouseReceipt.tenant_id == ctx["tenant_id"],
            WarehouseReceipt.status == "APPROVED",
            WarehouseReceipt.invoice_status == "PENDING",
        ).order_by(WarehouseReceipt.receipt_date.asc())
        if company_id:
            receipt_query = receipt_query.where(WarehouseReceipt.company_id == company_id)
        pending_receipts = (await uow.session.execute(receipt_query)).scalars().all()
        ap_query = select(FinancialDocument).where(
            FinancialDocument.tenant_id == ctx["tenant_id"],
            FinancialDocument.direction == "AP", FinancialDocument.balance_amount > 0,
        ).order_by(FinancialDocument.due_date.asc().nulls_last(), FinancialDocument.issue_date.asc())
        if company_id:
            ap_query = ap_query.where(FinancialDocument.company_id == company_id)
        open_payables = (await uow.session.execute(ap_query.limit(500))).scalars().all()
        bank_query = select(TreasuryAccount).where(
            TreasuryAccount.tenant_id == ctx["tenant_id"], TreasuryAccount.is_active.is_(True),
        ).order_by(TreasuryAccount.bank_code)
        if company_id:
            bank_query = bank_query.where(TreasuryAccount.company_id == company_id)
        banks = (await uow.session.execute(bank_query)).scalars().all()
        support_query = select(func.count(FinancialDocument.id)).where(
            FinancialDocument.tenant_id == ctx["tenant_id"],
            FinancialDocument.metadata_json["support_status"].astext == "PENDING_REVIEW",
        )
        if company_id:
            support_query = support_query.where(FinancialDocument.company_id == company_id)
        pending_support = (await uow.session.execute(support_query)).scalar_one()

    taxes = [row for row in accounts if row["account_code"].startswith(("24", "236", "238"))]
    bank_controls = [{
        "bank_code": bank.bank_code, "account_number_last4": bank.account_number[-4:],
        "ledger_account_code": bank.ledger_account_code,
        "treasury_balance": str(bank.current_balance),
        "ledger_period_movement": (accounts_by_code.get(bank.ledger_account_code) or {}).get("net_debit", "0"),
    } for bank in banks]
    return {
        "as_of": datetime.now(timezone.utc).isoformat(), "year": year, "month": month,
        "accounts": accounts, "tax_and_transitory_accounts": taxes,
        "bank_accounts": bank_controls,
        "pending_warehouse_invoices": [{
            "receipt_id": str(row.id), "receipt_number": row.receipt_number,
            "supplier_name": row.supplier_name, "supplier_nit": row.supplier_nit,
            "receipt_date": row.receipt_date.isoformat(), "accrual_amount": str(row.total_amount),
            "journal_entry_id": str(row.journal_entry_id) if row.journal_entry_id else None,
        } for row in pending_receipts],
        "open_payables": [{
            "document_id": str(row.id), "supplier_name": (row.metadata_json or {}).get("supplier_name", ""),
            "supplier_nit": (row.metadata_json or {}).get("supplier_nit"),
            "document": f"{row.series}-{row.number}", "issue_date": row.issue_date.isoformat(),
            "due_date": row.due_date.isoformat() if row.due_date else None,
            "balance": str(row.balance_amount), "support_status": (row.metadata_json or {}).get("support_status", "INVOICE"),
        } for row in open_payables],
        "pending_support_count": int(pending_support or 0),
        "interpretation": {
            "tax": "Saldos PUC tomados de asientos registrados; requieren validación del soporte y reglas aplicables antes de declaración.",
            "banks": "Muestra saldo auxiliar de tesorería y, por separado, el movimiento neto del año en la cuenta PUC; la conciliación bancaria debe considerar saldo inicial y extracto.",
            "transitory": "Las cuentas clase 23, incluyendo 2380, muestran provisiones que requieren conciliación documental.",
        },
    }


@router.get("/balance-sheet")
async def balance_sheet(year: int, month: int | None = None, company_id: str | None = None, ctx=Depends(get_current_context)):
    return await reporting_service().balance_sheet(ctx["tenant_id"], year=year, month=month, company_id=company_id)


@router.get("/income-statement")
async def income_statement(year: int, month: int | None = None, company_id: str | None = None, ctx=Depends(get_current_context)):
    return await reporting_service().income_statement(ctx["tenant_id"], year=year, month=month, company_id=company_id)


@router.get("/cash-flow")
async def cash_flow(year: int, month: int | None = None, company_id: str | None = None, ctx=Depends(get_current_context)):
    return await reporting_service().cash_flow(ctx["tenant_id"], year=year, month=month, company_id=company_id)


@router.get("/general-ledger/{account_code}")
async def general_ledger(account_code: str, year: int, month: int | None = None, limit: int = 500, ctx=Depends(get_current_context)):
    return await reporting_service().general_ledger(ctx["tenant_id"], account_code=account_code, year=year, month=month, limit=limit)


@router.get("/accounts-receivable/aging")
async def ar_aging(ctx=Depends(get_current_context)):
    return await reporting_service().aging(ctx["tenant_id"], direction="AR")


@router.get("/accounts-payable/aging")
async def ap_aging(ctx=Depends(get_current_context)):
    return await reporting_service().aging(ctx["tenant_id"], direction="AP")


@router.get("/financial-pack")
async def financial_pack(
    year: int,
    month: int | None = None,
    compare_year: int | None = None,
    compare_month: int | None = None,
    company_id: str | None = None,
    ctx=Depends(get_current_context),
):
    return await reporting_service().financial_pack(
        ctx["tenant_id"],
        year=year,
        month=month,
        compare_year=compare_year,
        compare_month=compare_month,
        company_id=company_id,
    )


@router.get("/financial-pack/xlsx")
async def financial_pack_xlsx(
    year: int,
    month: int | None = None,
    compare_year: int | None = None,
    compare_month: int | None = None,
    company_id: str | None = None,
    ctx=Depends(get_current_context),
):
    payload = await reporting_service().financial_pack(
        ctx["tenant_id"],
        year=year,
        month=month,
        compare_year=compare_year,
        compare_month=compare_month,
        company_id=company_id,
    )
    content = export_service().build_financial_pack_xlsx(payload)
    return {
        "filename": f"financial-pack-{payload['period']}.xlsx",
        "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "content_base64": b64encode(content).decode("ascii"),
    }


@router.get("/financial-pack/pdf")
async def financial_pack_pdf(
    year: int,
    month: int | None = None,
    compare_year: int | None = None,
    compare_month: int | None = None,
    company_id: str | None = None,
    ctx=Depends(get_current_context),
):
    payload = await reporting_service().financial_pack(
        ctx["tenant_id"],
        year=year,
        month=month,
        compare_year=compare_year,
        compare_month=compare_month,
        company_id=company_id,
    )
    content = export_service().build_financial_pack_pdf(payload)
    return {
        "filename": f"financial-pack-{payload['period']}.pdf",
        "mime_type": "application/pdf",
        "content_base64": b64encode(content).decode("ascii"),
    }


@router.get("/books/status")
async def books_status(year: int, month: int, ctx=Depends(get_current_context)):
    return await books_service().period_status(ctx["tenant_id"], year=year, month=month)


@router.post("/books/generate")
async def books_generate(payload: BooksGeneratePayload, ctx=Depends(get_current_context)):
    package = await books_service().generate_books(ctx["tenant_id"], year=payload.year, month=payload.month)
    period = f"{payload.year}-{payload.month:02d}"
    latest_version = 0
    for item in BOOK_PACKAGES.values():
        if item["tenant_id"] == ctx["tenant_id"] and item["period"] == period:
            latest_version = max(latest_version, int(item.get("version", 1)))
    package_id = str(uuid4())
    filename = f"libros_{payload.year}_{payload.month:02d}.zip"
    BOOK_PACKAGES[package_id] = {
        "tenant_id": ctx["tenant_id"],
        "created_at": datetime.now(timezone.utc),
        "filename": filename,
        "zip_base64": b64encode(package.zip_bytes).decode("ascii"),
        "files": [{"filename": name, "size": len(content.encode("utf-8"))} for name, content in package.files.items()],
        "period": period,
        "version": latest_version + 1,
        "status": "GENERATED",
        "submitted_submission_id": None,
    }

    # Keep memory bounded for local runtime usage.
    expires_before = datetime.now(timezone.utc) - timedelta(hours=6)
    for key in list(BOOK_PACKAGES.keys()):
        if BOOK_PACKAGES[key]["created_at"] < expires_before:
            del BOOK_PACKAGES[key]

    return {
        "package_id": package_id,
        "period": period,
        "version": BOOK_PACKAGES[package_id]["version"],
        "status": BOOK_PACKAGES[package_id]["status"],
        "filename": filename,
        "files": BOOK_PACKAGES[package_id]["files"],
        "download": {
            "filename": filename,
            "content_base64": BOOK_PACKAGES[package_id]["zip_base64"],
        },
    }


@router.get("/books/download/{package_id}")
async def books_download(package_id: str, ctx=Depends(get_current_context)):
    package = BOOK_PACKAGES.get(package_id)
    if not package or package["tenant_id"] != ctx["tenant_id"]:
        raise HTTPException(status_code=404, detail="Package not found")

    return {
        "package_id": package_id,
        "period": package["period"],
        "version": package["version"],
        "status": package["status"],
        "filename": package["filename"],
        "content_base64": package["zip_base64"],
        "generated_at": package["created_at"].isoformat(),
    }


@router.get("/books/packages")
async def books_packages(period: str | None = None, ctx=Depends(get_current_context)):
    rows = []
    for package_id, pkg in BOOK_PACKAGES.items():
        if pkg["tenant_id"] != ctx["tenant_id"]:
            continue
        if period and pkg["period"] != period:
            continue
        rows.append(
            {
                "package_id": package_id,
                "period": pkg["period"],
                "version": pkg["version"],
                "status": pkg["status"],
                "filename": pkg["filename"],
                "generated_at": pkg["created_at"].isoformat(),
                "files": pkg["files"],
                "submitted_submission_id": pkg.get("submitted_submission_id"),
            }
        )
    rows.sort(key=lambda item: (item["period"], item["version"]), reverse=True)
    return rows


@router.post("/books/packages/{package_id}/submit-dian")
async def books_submit_dian(package_id: str, ctx=Depends(get_current_context)):
    package = BOOK_PACKAGES.get(package_id)
    if not package or package["tenant_id"] != ctx["tenant_id"]:
        raise HTTPException(status_code=404, detail="Package not found")

    async with UnitOfWork(AsyncSessionLocal, ctx["tenant_id"]) as uow:
        submission = DianSubmission(
            tenant_id=ctx["tenant_id"],
            submission_type="BOOKS_PACKAGE",
            endpoint_type="DIAN",
            status="QUEUED",
            ticket=package_id,
            xml_hash=None,
            raw_response={"period": package["period"], "version": package["version"], "filename": package["filename"]},
        )
        uow.session.add(submission)
        await uow.commit()

    package["status"] = "SUBMITTED"
    package["submitted_submission_id"] = str(submission.id)
    return {
        "package_id": package_id,
        "status": package["status"],
        "submission_id": str(submission.id),
    }
