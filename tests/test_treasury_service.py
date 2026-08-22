from decimal import Decimal
from types import SimpleNamespace

from src.application.services.treasury_service import TreasuryService


def test_tax_alerts_detect_retencion_and_rete_fuente():
    document = SimpleNamespace(
        rete_fuente_amount=Decimal("12.00"),
        rete_ica_amount=Decimal("8.00"),
        metadata_json={},
    )

    alerts = TreasuryService.tax_alerts_for_document(document)

    assert any("rete_fuente" in alert for alert in alerts)
    assert any("retencion" in alert for alert in alerts)
