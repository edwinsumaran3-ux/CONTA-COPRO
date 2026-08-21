"""
Run all Alembic migrations directly against Railway PostgreSQL using asyncpg.
asyncpg execute() (without params) uses the simple query protocol which supports
multi-statement SQL including dollar-quoted strings.
"""
import asyncio
import asyncpg
import sys

DB_URL = "postgresql://postgres:jUPJZGuZbwYbGEVShaAzBtnYuURlXxdw@turntable.proxy.rlwy.net:30370/railway"

# All 11 revision IDs in order
REVISIONS = [
    "001_enterprise_core",
    "002_enterprise_expansion",
    "003_inventory_kardex_core",
    "004_rag_sunat_treasury_indexes",
    "005_hr_recruitment_ai",
    "006_hr_worker_extra_fields",
    "007_hr_payroll_tables",
    "008_payroll_audit_fields",
    "009_payroll_planilla_link",
    "010_ledger_reinforced_schema",
    "011_advanced_sql_engine",
]

# SQL for Python-only migrations (no .sql file)
MIGRATION_SQL = {
    "004_rag_sunat_treasury_indexes": """
CREATE INDEX IF NOT EXISTS idx_accounting_embeddings_entity
    ON accounting_embeddings(tenant_id, entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_treasury_movements_doc
    ON treasury_movements(tenant_id, financial_document_id, reconciliation_status);
""",

    "006_hr_worker_extra_fields": """
ALTER TABLE hr_workers ADD COLUMN IF NOT EXISTS pension_system VARCHAR(30);
""",

    "008_payroll_audit_fields": """
ALTER TABLE libro_diario ADD COLUMN IF NOT EXISTS created_by UUID;
ALTER TABLE libro_diario ADD COLUMN IF NOT EXISTS reference_document_id UUID;
ALTER TABLE libro_diario ADD COLUMN IF NOT EXISTS reference_document_type VARCHAR(50);
ALTER TABLE libro_diario ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'CONFIRMADO';
ALTER TABLE libro_diario ADD COLUMN IF NOT EXISTS motivo_anulacion TEXT;
ALTER TABLE libro_diario ADD COLUMN IF NOT EXISTS centro_costo VARCHAR(10);
CREATE INDEX IF NOT EXISTS idx_libro_diario_created_by ON libro_diario(created_by);
CREATE INDEX IF NOT EXISTS idx_libro_diario_status ON libro_diario(status);
CREATE INDEX IF NOT EXISTS idx_libro_diario_reference ON libro_diario(reference_document_id);
CREATE INDEX IF NOT EXISTS idx_libro_diario_centro_costo ON libro_diario(centro_costo);
""",

    "009_payroll_planilla_link": """
CREATE TABLE IF NOT EXISTS planillas_calculadas (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    company_id UUID,
    trabajador_id UUID NOT NULL REFERENCES hr_workers(id) ON DELETE CASCADE,
    periodo_mes VARCHAR(7) NOT NULL,
    boleta_path TEXT,
    liquidacion_path TEXT,
    asiento_contable_id UUID REFERENCES libro_diario(id) ON DELETE SET NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'POSTED',
    created_at TIMESTAMPTZ DEFAULT now(),
    CONSTRAINT uq_planilla_trabajador_periodo UNIQUE (tenant_id, trabajador_id, periodo_mes)
);
CREATE INDEX IF NOT EXISTS idx_planillas_calculadas_trabajador ON planillas_calculadas(trabajador_id);
CREATE INDEX IF NOT EXISTS idx_planillas_calculadas_asiento ON planillas_calculadas(asiento_contable_id);
""",

    "010_ledger_reinforced_schema": """
ALTER TABLE journal_entries ALTER COLUMN total_debit TYPE NUMERIC(18, 4);
ALTER TABLE journal_entries ALTER COLUMN total_credit TYPE NUMERIC(18, 4);
ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS tipo_cambio NUMERIC(6,4) NOT NULL DEFAULT 1.0000;
ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS estado_asiento VARCHAR(20) NOT NULL DEFAULT 'VALIDADO';
ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS validar_status VARCHAR(30) NOT NULL DEFAULT 'OK';
ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS tipo_asiento_id INTEGER NOT NULL DEFAULT 1;
ALTER TABLE journal_entries ADD COLUMN IF NOT EXISTS asiento_num VARCHAR(24);
ALTER TABLE journal_entries DISABLE TRIGGER trg_no_update_journal_entries;
ALTER TABLE journal_lines DISABLE TRIGGER trg_no_update_journal_lines;
ALTER TABLE journal_lines ALTER COLUMN debit TYPE NUMERIC(18, 4);
ALTER TABLE journal_lines ALTER COLUMN credit TYPE NUMERIC(18, 4);
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS tipo_cambio NUMERIC(6,4) NOT NULL DEFAULT 1.0000;
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS debe_mn NUMERIC(18,4) GENERATED ALWAYS AS (debit * tipo_cambio) STORED;
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS haber_mn NUMERIC(18,4) GENERATED ALWAYS AS (credit * tipo_cambio) STORED;
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS periodo_fiscal VARCHAR(7);
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS modulo_origen VARCHAR(20);
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS linea_idx INTEGER;
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS comp_tipo CHAR(2);
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS comp_fecha_emision DATE;
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS comp_fecha_vencimiento DATE;
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS tercero_tipo_doc CHAR(1);
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS tercero_num VARCHAR(15);
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS tercero_razon_social VARCHAR(255);
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS estado_asiento VARCHAR(20) NOT NULL DEFAULT 'VALIDADO';
ALTER TABLE journal_lines ADD COLUMN IF NOT EXISTS validar_status VARCHAR(30) NOT NULL DEFAULT 'OK';
ALTER TABLE journal_lines ENABLE TRIGGER trg_no_update_journal_lines;
ALTER TABLE journal_entries ENABLE TRIGGER trg_no_update_journal_entries;
ALTER TABLE journal_lines ALTER COLUMN periodo_fiscal SET DEFAULT '';
UPDATE journal_lines SET periodo_fiscal = '' WHERE periodo_fiscal IS NULL;
ALTER TABLE journal_lines ALTER COLUMN periodo_fiscal SET NOT NULL;
ALTER TABLE journal_lines ALTER COLUMN modulo_origen SET DEFAULT '';
UPDATE journal_lines SET modulo_origen = '' WHERE modulo_origen IS NULL;
ALTER TABLE journal_lines ALTER COLUMN modulo_origen SET NOT NULL;
ALTER TABLE journal_lines ALTER COLUMN linea_idx SET DEFAULT 0;
UPDATE journal_lines SET linea_idx = 0 WHERE linea_idx IS NULL;
ALTER TABLE journal_lines ALTER COLUMN linea_idx SET NOT NULL;
CREATE INDEX IF NOT EXISTS ix_jl_periodo_modulo_cuenta ON journal_lines(periodo_fiscal, modulo_origen, account_code);
CREATE INDEX IF NOT EXISTS ix_jl_estado_validar ON journal_lines(estado_asiento, validar_status);
CREATE INDEX IF NOT EXISTS ix_jl_tenant_periodo ON journal_lines(tenant_id, periodo_fiscal);
CREATE INDEX IF NOT EXISTS ix_jl_tercero ON journal_lines(tenant_id, tercero_num);
CREATE INDEX IF NOT EXISTS ix_jl_comprobante ON journal_lines(tenant_id, comp_tipo, document_series, document_number);
CREATE INDEX IF NOT EXISTS ix_je_tenant_periodo_modulo ON journal_entries(tenant_id, entry_date, source_module);
CREATE INDEX IF NOT EXISTS ix_je_asiento_num ON journal_entries(tenant_id, asiento_num);
""",

    "011_advanced_sql_engine": """
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_trial_balance AS
SELECT
    je.tenant_id,
    jl.account_code,
    ca.name                                 AS account_name,
    ca.account_class,
    ca.nature,
    EXTRACT(YEAR  FROM je.entry_date)::INT  AS year,
    EXTRACT(MONTH FROM je.entry_date)::INT  AS month,
    SUM(jl.debit)                           AS total_debit,
    SUM(jl.credit)                          AS total_credit,
    SUM(jl.debit) - SUM(jl.credit)          AS balance
FROM  journal_entries je
JOIN  journal_lines jl
       ON jl.entry_id  = je.id
LEFT  JOIN chart_accounts ca
       ON ca.code      = jl.account_code
      AND ca.tenant_id = je.tenant_id
WHERE je.estado_asiento = 'VALIDADO'
GROUP BY je.tenant_id, jl.account_code,
         ca.name, ca.account_class, ca.nature,
         EXTRACT(YEAR  FROM je.entry_date),
         EXTRACT(MONTH FROM je.entry_date)
WITH NO DATA;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_trial_balance_pk
    ON mv_trial_balance (tenant_id, account_code, year, month);

REFRESH MATERIALIZED VIEW mv_trial_balance;

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_period_summary AS
SELECT
    je.tenant_id,
    EXTRACT(YEAR  FROM je.entry_date)::INT  AS year,
    EXTRACT(MONTH FROM je.entry_date)::INT  AS month,
    COUNT(DISTINCT je.id)                   AS entry_count,
    SUM(je.total_debit)                     AS total_debit,
    SUM(CASE WHEN LEFT(jl.account_code,1)='7'
             THEN jl.credit ELSE 0 END)     AS total_revenue,
    SUM(CASE WHEN LEFT(jl.account_code,1)='6'
             THEN jl.debit  ELSE 0 END)     AS total_expense,
    SUM(CASE WHEN jl.document_type IN ('01','03')
                  AND LEFT(jl.account_code,2)='40'
             THEN jl.credit ELSE 0 END)     AS igv_ventas,
    SUM(CASE WHEN jl.document_type IN ('01','03')
                  AND LEFT(jl.account_code,2)='40'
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

CREATE OR REPLACE FUNCTION compute_row_hash(
    p_previous_hash TEXT,
    p_entry_data    TEXT
) RETURNS TEXT
LANGUAGE sql
IMMUTABLE
PARALLEL SAFE
AS $$
    SELECT encode(
        hmac(
            (COALESCE(p_previous_hash,'') || '|' || p_entry_data)::bytea,
            current_setting('app.ledger_hmac_secret', true)::bytea,
            'sha256'
        ),
        'hex'
    );
$$;

CREATE OR REPLACE FUNCTION recalculate_cpp(
    p_tenant_id  UUID,
    p_product_id UUID
) RETURNS TABLE(
    movement_id   UUID,
    new_unit_cost NUMERIC(18,6),
    running_stock NUMERIC(18,4)
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_qty  NUMERIC(18,4) := 0;
    v_cost NUMERIC(18,6) := 0;
    rec    RECORD;
BEGIN
    FOR rec IN
        SELECT id, movement_type, quantity, unit_cost
        FROM   kardex_movements
        WHERE  tenant_id  = p_tenant_id
          AND  product_id = p_product_id
        ORDER  BY movement_date, created_at
    LOOP
        IF rec.movement_type IN (
            'INGRESO', 'COMPRA', 'DEVOLUCION_SALIDA', 'AJUSTE_POSITIVO'
        ) THEN
            v_cost := (v_qty * v_cost + rec.quantity * rec.unit_cost)
                      / NULLIF(v_qty + rec.quantity, 0);
            v_qty  := v_qty + rec.quantity;
        ELSE
            v_qty := v_qty - rec.quantity;
        END IF;

        UPDATE kardex_movements
           SET unit_cost = v_cost
         WHERE id = rec.id;

        movement_id   := rec.id;
        new_unit_cost := v_cost;
        running_stock := v_qty;
        RETURN NEXT;
    END LOOP;
END;
$$;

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
       AND LEFT(jl.account_code, 1) IN ('6', '9')
       AND COALESCE(TRIM(jl.cost_center), '') = '';

    IF v_missing_cc > 0 THEN
        RAISE EXCEPTION
            'PERIOD CLOSE BLOCKED: % línea(s) clase 6/9 sin centro de costo en %-%',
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

DROP TRIGGER IF EXISTS trg_period_close_validate ON accounting_periods;

CREATE TRIGGER trg_period_close_validate
    BEFORE UPDATE ON accounting_periods
    FOR EACH ROW
    EXECUTE FUNCTION trg_validate_period_close_fn();

CREATE INDEX IF NOT EXISTS idx_je_tenant_period_status
    ON journal_entries (tenant_id, entry_date, estado_asiento);

CREATE INDEX IF NOT EXISTS idx_je_tenant_validar
    ON journal_entries (tenant_id, validar_status)
    WHERE validar_status != 'OK';

CREATE INDEX IF NOT EXISTS idx_jl_account_entry
    ON journal_lines (account_code, entry_id);

CREATE INDEX IF NOT EXISTS idx_jl_cost_center_null
    ON journal_lines (entry_id)
    WHERE COALESCE(TRIM(cost_center), '') = ''
      AND LEFT(account_code, 1) IN ('6', '9');
""",
}

# SQL file mapping (revision -> sql file path)
SQL_FILES = {
    "001_enterprise_core": "sql/001_enterprise_core.sql",
    "002_enterprise_expansion": "sql/002_enterprise_expansion.sql",
    "003_inventory_kardex_core": "sql/004_inventory_kardex_core.sql",
    "005_hr_recruitment_ai": "sql/005_hr_recruitment_ai.sql",
    "007_hr_payroll_tables": "sql/007_hr_payroll_tables.sql",
}


async def run_migrations():
    print(f"Connecting to Railway PostgreSQL...")
    conn = await asyncpg.connect(DB_URL, ssl="require")
    print("Connected.")

    try:
        # Create alembic_version table if not exists
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS alembic_version (
                version_num VARCHAR(32) NOT NULL,
                CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
            )
        """)
        print("alembic_version table ready.")

        # Get already applied migrations
        applied = set(r["version_num"] for r in await conn.fetch("SELECT version_num FROM alembic_version"))
        print(f"Already applied: {applied or 'none'}")

        for rev in REVISIONS:
            if rev in applied:
                print(f"  [SKIP] {rev} (already applied)")
                continue

            print(f"  [RUN]  {rev}...")

            if rev in SQL_FILES:
                sql = open(SQL_FILES[rev], encoding="utf-8").read()
            elif rev in MIGRATION_SQL:
                sql = MIGRATION_SQL[rev]
            else:
                print(f"    WARNING: no SQL for {rev}, skipping schema but marking applied")
                sql = ""

            if sql.strip():
                await conn.execute(sql)

            # Special post-step for 001: check pg_vector extension
            if rev == "001_enterprise_core":
                has_vector = await conn.fetchval(
                    "SELECT 1 FROM pg_available_extensions WHERE name = 'vector' LIMIT 1"
                )
                if has_vector:
                    await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
                    await conn.execute(
                        "ALTER TABLE accounting_embeddings ADD COLUMN IF NOT EXISTS embedding vector(768)"
                    )

            await conn.execute(
                "INSERT INTO alembic_version (version_num) VALUES ($1)", rev
            )
            print(f"    OK.")

        print("\nAll migrations complete!")

        # Summary
        tables = await conn.fetch(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
        )
        print(f"Tables created: {len(tables)}")
        for t in tables:
            print(f"  - {t['tablename']}")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(run_migrations())
