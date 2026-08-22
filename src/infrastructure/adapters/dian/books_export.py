"""Exportacion de libros contables DIAN (Colombia).

Sustituye al sistema de libros electronicos del regimen anterior (SLE-PLE), que no
tienen equivalente 1:1 en el regimen colombiano. La DIAN no exige un formato
electronico unico de libros para todas las empresas (aplica solo a Grandes
Contribuyentes via el sistema de facturacion), asi que este modulo genera:

  - Libro Diario  (todas las lineas de asiento, orden cronologico)
  - Libro Mayor   (saldos acumulados por cuenta y periodo)
  - Auxiliar de Ventas   (documentos AR con IVA discriminado)
  - Auxiliar de Compras  (documentos AP con IVA discriminado)

Formato: CSV UTF-8 con separador ';' (estandar de hojas de calculo en
Colombia), empaquetado en un .zip para mantener compatibilidad con el
contrato de la API anterior (books_export -> bytes de un zip).
"""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import date
from decimal import Decimal


def _decimal_str(value) -> str:
    if value is None:
        return "0.00"
    return str(Decimal(str(value)).quantize(Decimal("0.01")))


def _zip_single_csv(filename: str, rows: list[list[str]]) -> bytes:
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer, delimiter=";", lineterminator="\n")
    for row in rows:
        writer.writerow(row)

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(filename, csv_buffer.getvalue().encode("utf-8-sig"))
    return zip_buffer.getvalue()


class LibroDiarioGenerator:
    """Genera Libro Diario y Libro Mayor a partir de lineas de asiento ya
    posteadas. 'operations' es una lista de dicts con, como minimo:
    entry_date, description, account_code, account_name, debit, credit,
    document_type, document_series, document_number, partner_nit.
    """

    def generate_daily_book(self, company_nit: str, period: str, operations: list[dict]) -> bytes:
        header = [
            "Fecha", "NIT Empresa", "Periodo", "Cuenta", "Nombre Cuenta",
            "Debito", "Credito", "Tipo Doc", "Serie", "Numero", "NIT Tercero", "Descripcion",
        ]
        rows: list[list[str]] = [header]
        for op in sorted(operations, key=lambda o: str(o.get("entry_date") or "")):
            entry_date = op.get("entry_date")
            entry_date_str = entry_date.isoformat() if isinstance(entry_date, date) else str(entry_date or "")
            rows.append([
                entry_date_str,
                company_nit,
                period,
                str(op.get("account_code", "")),
                str(op.get("account_name", "")),
                _decimal_str(op.get("debit")),
                _decimal_str(op.get("credit")),
                str(op.get("document_type", "")),
                str(op.get("document_series", op.get("serie", ""))),
                str(op.get("document_number", op.get("number", ""))),
                str(op.get("partner_nit", op.get("partner_nit", ""))),
                str(op.get("description", "")),
            ])
        filename = f"LIBRO_DIARIO_{company_nit}_{period}.csv"
        return _zip_single_csv(filename, rows)

    def generate_general_ledger(self, company_nit: str, period: str, operations: list[dict]) -> bytes:
        """Libro Mayor: acumula debito/credito por cuenta dentro del periodo."""
        totals: dict[str, dict] = {}
        for op in operations:
            code = str(op.get("account_code", ""))
            bucket = totals.setdefault(code, {
                "account_name": op.get("account_name", ""),
                "debit": Decimal("0.00"),
                "credit": Decimal("0.00"),
            })
            bucket["debit"] += Decimal(str(op.get("debit") or "0.00"))
            bucket["credit"] += Decimal(str(op.get("credit") or "0.00"))
            if not bucket["account_name"] and op.get("account_name"):
                bucket["account_name"] = op.get("account_name")

        header = ["NIT Empresa", "Periodo", "Cuenta", "Nombre Cuenta", "Total Debito", "Total Credito", "Saldo"]
        rows: list[list[str]] = [header]
        for code in sorted(totals.keys()):
            bucket = totals[code]
            saldo = bucket["debit"] - bucket["credit"]
            rows.append([
                company_nit, period, code, str(bucket["account_name"]),
                _decimal_str(bucket["debit"]), _decimal_str(bucket["credit"]), _decimal_str(saldo),
            ])
        filename = f"LIBRO_MAYOR_{company_nit}_{period}.csv"
        return _zip_single_csv(filename, rows)


class AuxiliaryBooksGenerator:
    """Auxiliares de ventas y compras con IVA discriminado, a partir de
    FinancialDocument (direction AR/AP)."""

    def generate_sales_auxiliary(self, company_nit: str, period: str, documents: list[dict]) -> bytes:
        header = [
            "Fecha Emision", "Tipo Doc", "Serie", "Numero", "NIT Cliente",
            "Base Gravable", "IVA", "Rete Fuente", "Rete IVA", "Rete ICA", "Total", "Estado DIAN",
        ]
        rows: list[list[str]] = [header]
        for doc in documents:
            issue_date = doc.get("issue_date")
            issue_date_str = issue_date.isoformat() if isinstance(issue_date, date) else str(issue_date or "")
            rows.append([
                issue_date_str,
                str(doc.get("document_type", "")),
                str(doc.get("series", "")),
                str(doc.get("number", "")),
                str(doc.get("customer_nit", doc.get("customer_nit", ""))),
                _decimal_str(doc.get("taxable_amount")),
                _decimal_str(doc.get("tax_amount")),
                _decimal_str(doc.get("rete_fuente_amount")),
                _decimal_str(doc.get("rete_iva_amount")),
                _decimal_str(doc.get("rete_ica_amount")),
                _decimal_str(doc.get("total_amount")),
                str(doc.get("dian_status", doc.get("dian_status", ""))),
            ])
        filename = f"AUXILIAR_VENTAS_{company_nit}_{period}.csv"
        return _zip_single_csv(filename, rows)

    def generate_purchase_auxiliary(self, company_nit: str, period: str, documents: list[dict]) -> bytes:
        header = [
            "Fecha Emision", "Tipo Doc", "Serie", "Numero", "NIT Proveedor",
            "Base Gravable", "IVA", "Rete Fuente", "Rete IVA", "Rete ICA", "Total", "Estado DIAN",
        ]
        rows: list[list[str]] = [header]
        for doc in documents:
            issue_date = doc.get("issue_date")
            issue_date_str = issue_date.isoformat() if isinstance(issue_date, date) else str(issue_date or "")
            rows.append([
                issue_date_str,
                str(doc.get("document_type", "")),
                str(doc.get("series", "")),
                str(doc.get("number", "")),
                str(doc.get("supplier_nit", doc.get("supplier_nit", ""))),
                _decimal_str(doc.get("taxable_amount")),
                _decimal_str(doc.get("tax_amount")),
                _decimal_str(doc.get("rete_fuente_amount")),
                _decimal_str(doc.get("rete_iva_amount")),
                _decimal_str(doc.get("rete_ica_amount")),
                _decimal_str(doc.get("total_amount")),
                str(doc.get("dian_status", doc.get("dian_status", ""))),
            ])
        filename = f"AUXILIAR_COMPRAS_{company_nit}_{period}.csv"
        return _zip_single_csv(filename, rows)
