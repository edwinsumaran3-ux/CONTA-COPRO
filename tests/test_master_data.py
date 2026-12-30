from src.api.routes.master_data import _seed_tenant_nit


def test_seed_puc_fallback_nit_fits_legacy_column():
    assert _seed_tenant_nit("", "11111111-1111-1111-1111-111111111111") == "11111111111"


def test_seed_puc_preserves_nit_with_check_digit():
    assert _seed_tenant_nit("900123456-7", "11111111-1111-1111-1111-111111111111") == "900123456-7"
