"""Registros de recepcion de almacen con remision y factura pendiente."""
from alembic import op

revision = "017_warehouse_receipts"
down_revision = "016_missing_model_columns"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE IF NOT EXISTS warehouse_receipts (
            id UUID PRIMARY KEY,
            tenant_id UUID NOT NULL,
            company_id UUID NULL,
            receipt_number VARCHAR(40) NOT NULL,
            support_type VARCHAR(20) NOT NULL DEFAULT 'REMISION',
            supplier_name TEXT NOT NULL,
            supplier_nit VARCHAR(20) NULL,
            receipt_date DATE NOT NULL,
            warehouse_id UUID NOT NULL,
            cost_center VARCHAR(80) NULL,
            total_amount NUMERIC(18,2) NOT NULL,
            invoice_iva NUMERIC(18,2) NOT NULL DEFAULT 0,
            lines_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            status VARCHAR(20) NOT NULL DEFAULT 'PENDING_APPROVAL',
            invoice_status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
            invoice_reference VARCHAR(80) NULL,
            journal_entry_id UUID NULL,
            approved_by VARCHAR(100) NULL,
            approved_at TIMESTAMPTZ NULL,
            created_by VARCHAR(100) NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_warehouse_receipt_number UNIQUE (tenant_id, receipt_number)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_warehouse_receipts_tenant_id ON warehouse_receipts (tenant_id)")


def downgrade():
    op.execute("DROP TABLE IF EXISTS warehouse_receipts")
