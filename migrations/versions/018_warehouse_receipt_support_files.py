"""Attach JPG/PNG/PDF support files to warehouse receipts."""
from alembic import op

revision = "018_warehouse_receipt_support_files"
down_revision = "017_warehouse_receipts"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE warehouse_receipts ADD COLUMN IF NOT EXISTS support_file_name VARCHAR(255)")
    op.execute("ALTER TABLE warehouse_receipts ADD COLUMN IF NOT EXISTS support_file_mime VARCHAR(80)")
    op.execute("ALTER TABLE warehouse_receipts ADD COLUMN IF NOT EXISTS support_file_content BYTEA")


def downgrade():
    op.execute("ALTER TABLE warehouse_receipts DROP COLUMN IF EXISTS support_file_content")
    op.execute("ALTER TABLE warehouse_receipts DROP COLUMN IF EXISTS support_file_mime")
    op.execute("ALTER TABLE warehouse_receipts DROP COLUMN IF EXISTS support_file_name")
