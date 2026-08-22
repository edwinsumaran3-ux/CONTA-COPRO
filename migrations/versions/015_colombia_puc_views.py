"""015_colombia_puc_views — Alinea vistas materializadas y trigger de cierre
a la semantica del PUC colombiano (Decreto 2650).

Problema corregido: mv_period_summary y trg_validate_period_close_fn fueron
creados con semantica del PCGE peruano:
  - ingresos = clase 7 (PCGE)      -> PUC CO: clase 4 (Ingresos)
  - gastos   = clase 6 (PCGE)      -> PUC CO: clases 5 y 6 (Gastos/Costos ventas)
  - IVA      = cuenta 40x (PCGE)   -> PUC CO: grupo 24 (Impuestos por pagar / IVA)
  - centro de costo obligatorio en clases 6 y 9 -> PUC CO: clases 5, 6 y 7

Los nombres de columna se conservan (total_revenue, total_expense, igv_ventas,
igv_compras) para no romper consumidores existentes; solo cambia la logica.

revision: 015_colombia_puc_views
"""
from alembic import op

revision = "015_colombia_puc_views"
down_revision = "014_colombia_schema_rename"
branch_labels = None
depends_on = None

UPGRADE_SQL = """
-- ------------------------------------------------------------------
-- 1) mv_period_summary con semantica PUC colombiano
--    (mismos nombres de columna, logica corregida)
-- ------------------------------------------------------------------
DROP MATERIALIZED VIEW IF EXISTS mv_period_summary;

CREATE MATERIALIZED VIEW mv_period_summary AS
SELECT
    je.tenant_id,
    EXTRACT(YEAR  FROM je.entry_date)::INT  AS year,
    EXTRACT(MONTH FROM je.entry_date)::INT  AS month,
    COUNT(DISTINCT je.id)                   AS entry_count,
    SUM(je.total_debit)                     AS total_debit,
    -- Ingresos: clase 4 al HABER (PUC CO)
    SUM(CASE WHEN LEFT(jl.account_code, 1) = '4'
             THEN jl.credit ELSE 0 END)     AS total_revenue,
    -- Gastos + Costos de ventas: clases 5 y 6 al DEBE (PUC CO)
    SUM(CASE WHEN LEFT(jl.account_code, 1) IN ('5', '6')
             THEN jl.debit  ELSE 0 END)     AS total_expense,
    -- IVA generado (2408xx) al HABER
    SUM(CASE WHEN LEFT(jl.account_code, 2) = '24'
             THEN jl.credit ELSE 0 END)     AS igv_ventas,
    -- IVA descontable / retenido (2408xx) al DEBE
    SUM(CASE WHEN LEFT(jl.account_code, 2) = '24'
             THEN jl.debit  ELSE 0 END)     AS igv_compras,
    COUNT(CASE WHEN je.validar_status != 'OK' THEN 1 END) AS entries_with_issues
FROM  journal_entries je
JOIN  journal_lines jl ON jl.entry_id = je.id
GROUP BY je.tenant_id,
         EXTRACT(YEAR  FROM je.entry_date),
         EXTRACT(MONTH FROM je.entry_date)
WITH NO DATA;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_period_summary_pk
    ON mv_period_summary (tenant_id, year, month);

REFRESH MATERIALIZED VIEW mv_period_summary;

-- ------------------------------------------------------------------
-- 2) Trigger de cierre de periodo: centro de costo obligatorio en
--    clases 5 (gastos), 6 (costos de ventas) y 7 (costos de produccion)
-- ------------------------------------------------------------------
CREATE OR REPLACE FUNCTION trg_validate_period_close_fn()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_unbalanced INT;
    v_missing_cc INT;
BEGIN
    IF NOT (NEW.is_closed AND NOT OLD.is_closed) THEN
        RETURN NEW;
    END IF;

    SELECT COUNT(*)
      INTO v_unbalanced
      FROM journal_entries
     WHERE tenant_id = NEW.tenant_id
       AND EXTRACT(YEAR  FROM entry_date)::INT = NEW.year
       AND EXTRACT(MONTH FROM entry_date)::INT = NEW.month
       AND validar_status != 'OK';

    IF v_unbalanced > 0 THEN
        RAISE EXCEPTION
            'PERIOD CLOSE BLOCKED: % asiento(s) con estado != OK en %-%',
            v_unbalanced, NEW.year, NEW.month
            USING ERRCODE = 'P0002';
    END IF;

    SELECT COUNT(*)
      INTO v_missing_cc
      FROM journal_lines jl
      JOIN journal_entries je ON je.id = jl.entry_id
     WHERE je.tenant_id = NEW.tenant_id
       AND EXTRACT(YEAR  FROM je.entry_date)::INT = NEW.year
       AND EXTRACT(MONTH FROM je.entry_date)::INT = NEW.month
       AND LEFT(jl.account_code, 1) IN ('5', '6', '7')
       AND COALESCE(TRIM(jl.cost_center), '') = '';

    IF v_missing_cc > 0 THEN
        RAISE EXCEPTION
            'PERIOD CLOSE BLOCKED: % linea(s) clase 5/6/7 sin centro de costo en %-%',
            v_missing_cc, NEW.year, NEW.month
            USING ERRCODE = 'P0003';
    END IF;

    INSERT INTO outbox_events (
        id, aggregate_root_id, event_type, event_data, published_at
    ) VALUES (
        gen_random_uuid(),
        NEW.id::TEXT,
        'PERIOD_CLOSED',
        json_build_object(
            'tenant_id', NEW.tenant_id,
            'year',      NEW.year,
            'month',     NEW.month
        )::TEXT,
        NULL
    )
    ON CONFLICT DO NOTHING;

    RETURN NEW;
END;
$$;

-- ------------------------------------------------------------------
-- 3) Indice parcial coherente con clases 5/6/7
-- ------------------------------------------------------------------
DROP INDEX IF EXISTS idx_jl_cost_center_null;

CREATE INDEX IF NOT EXISTS idx_jl_cost_center_null
    ON journal_lines (entry_id)
    WHERE COALESCE(TRIM(cost_center), '') = ''
      AND LEFT(account_code, 1) IN ('5', '6', '7');
"""

DOWNGRADE_SQL = """
-- Revierte a la semantica anterior (solo si fuese necesario)
DROP MATERIALIZED VIEW IF EXISTS mv_period_summary;
"""


def upgrade() -> None:
    op.execute(UPGRADE_SQL)


def downgrade() -> None:
    op.execute(DOWNGRADE_SQL)