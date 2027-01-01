from decimal import Decimal
from types import SimpleNamespace

from src.application.dto.ledger import JournalEntryListItem
from src.application.services.ledger_posting_service import LedgerPostingService
from src.application.services.treasury_service import TreasuryService


def _purchase_lines():
    return [
        {"account_code": "606005", "account_name": "Suministros", "debit": Decimal("100.00"), "credit": Decimal("0.00")},
        {"account_code": "240805", "account_name": "IVA descontable", "debit": Decimal("19.00"), "credit": Decimal("0.00")},
        {"account_code": "220505", "account_name": "Proveedores nacionales", "debit": Decimal("0.00"), "credit": Decimal("119.00")},
    ]


def test_credit_purchase_keeps_supplier_haber_and_balances():
    service = LedgerPostingService(None, None)
    lines = service._normalize_lines_to_puc(
        _purchase_lines(),
        payment_type="CREDITO",
        payment_account="220505",
        payment_account_name="Cuentas por pagar comerciales",
        doc_type="01",
        serie="F001",
        number="TEST-0001",
        supplier_nit="901234567",
        cost_center="OPS-PROD",
    )

    debit = sum(line["debit"] for line in lines)
    credit = sum(line["credit"] for line in lines)
    assert debit == credit == Decimal("119.00")
    assert any(line["account_code"] == "220505" and line["credit"] == Decimal("119.00") for line in lines)


def test_contado_purchase_credits_selected_payment_account():
    service = LedgerPostingService(None, None)
    lines = service._normalize_lines_to_puc(
        _purchase_lines(),
        payment_type="CONTADO",
        payment_account="111005",
        payment_account_name="Bancos nacionales",
        doc_type="01",
        serie="F001",
        number="TEST-0002",
        supplier_nit="901234567",
        cost_center="OPS-PROD",
    )

    credit_line = next(line for line in lines if line["credit"] > 0)
    assert credit_line["account_code"] == "111005"
    assert sum(line["debit"] for line in lines) == sum(line["credit"] for line in lines)


def test_journal_list_contract_exposes_posted_status_separately_from_dian():
    row = JournalEntryListItem(
        id="entry-1",
        entry_date="2026-12-31",
        period="2026-12",
        description="Compra de prueba",
        source_module="PURCHASING",
        currency="COP",
        total_debit="119.00",
        total_credit="119.00",
        row_hash="hash",
        previous_hash="previous",
        status="POSTED",
    )

    payload = row.model_dump()
    assert payload["status"] == "POSTED"
    assert payload["dian_status"] is None


def test_purchase_retention_interpretation_uses_puc_liability_accounts():
    alerts = TreasuryService.tax_alerts_for_document(SimpleNamespace(
        direction="AP", rete_fuente_amount=Decimal("10"), rete_iva_amount=Decimal("5"), rete_ica_amount=Decimal("2")
    ))

    assert any("2365" in alert for alert in alerts)
    assert any("2367" in alert for alert in alerts)
    assert any("2368" in alert for alert in alerts)
    assert not any("24084" in alert or "236705" in alert for alert in alerts)


def test_sales_retention_interpretation_uses_puc_receivable_accounts():
    alerts = TreasuryService.tax_alerts_for_document(SimpleNamespace(
        direction="AR", rete_fuente_amount=Decimal("10"), rete_iva_amount=Decimal("5"), rete_ica_amount=Decimal("2")
    ))

    assert any("135515" in alert for alert in alerts)
    assert any("135517" in alert for alert in alerts)
    assert any("135518" in alert for alert in alerts)


def test_purchase_ai_retention_lines_are_normalized_to_puc_tax_liabilities():
    service = LedgerPostingService(None, None)
    cases = [
        ({"line_type": "RETE_FUENTE", "account_code": "236705", "debit": "0", "credit": "10"}, "236540"),
        ({"line_type": "RETE_IVA", "account_code": "24084", "debit": "10", "credit": "0"}, "236701"),
        ({"line_type": "RETE_ICA", "account_code": "24084", "debit": "0", "credit": "5"}, "236801"),
    ]

    for raw, expected_code in cases:
        line = service._normalize_purchase_retention_line(raw)
        assert line["account_code"] == expected_code
        assert line["debit"] == Decimal("0.00")
        assert Decimal(str(line["credit"])) > 0


def test_purchase_payment_account_uses_explicit_cash_account_and_credit_stays_220505():
    service = LedgerPostingService(None, None)

    assert service._get_payment_account({"cash_account": "111005"}, "CONTADO")[0] == "111005"
    assert service._get_payment_account({"cash_account": "111005"}, "CREDITO")[0] == "220505"
