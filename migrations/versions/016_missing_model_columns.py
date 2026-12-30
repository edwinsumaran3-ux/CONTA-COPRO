"""Columnas que el modelo declara y ninguna migración anterior creaba."""
from alembic import op

revision = "016_missing_model_columns"
down_revision = "015_colombia_puc_views"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE tax_determinations ADD COLUMN IF NOT EXISTS ica_payable NUMERIC(18,2) NOT NULL DEFAULT 0")
    op.execute("ALTER TABLE hr_workers ADD COLUMN IF NOT EXISTS direccion_registraduria TEXT")


def downgrade():
    op.execute("ALTER TABLE hr_workers DROP COLUMN IF EXISTS direccion_registraduria")
    op.execute("ALTER TABLE tax_determinations DROP COLUMN IF EXISTS ica_payable")
