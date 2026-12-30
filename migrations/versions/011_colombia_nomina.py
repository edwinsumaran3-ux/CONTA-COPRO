"""011_colombia_nomina — Migración Colombia: amplía cedula, agrega campos de nómina colombiana.

Revision ID: 011_colombia_nomina
Revises: 010_ledger_reinforced_schema
Create Date: 2026-06-03

Normas: CST · Ley 100/1993 · Decreto 1072/2015 · Decreto 2649/1993 (PUC)
"""

from alembic import op
import sqlalchemy as sa

revision = "011_colombia_nomina"
down_revision = "011_advanced_sql_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # En este punto de la cadena la columna aún se llama "dni"; 014 la renombra
    # a documento_identidad.
    # 1. Ampliar Cédula de Ciudadanía: String(8) → String(12)
    op.alter_column(
        "hr_workers", "dni",
        existing_type=sa.String(8),
        type_=sa.String(12),
        existing_nullable=False,
        comment="Cédula de Ciudadanía Colombia (5-12 dígitos)",
    )

    # 2. sueldo_pactado: Numeric(18,2) → Numeric(18,0) — COP no usa centavos en nómina
    op.alter_column(
        "hr_workers", "sueldo_pactado",
        existing_type=sa.Numeric(18, 2),
        type_=sa.Numeric(18, 0),
        existing_nullable=False,
    )

    # Las cuentas PUC de nómina no se siembran aquí: chart_accounts es por
    # empresa (tenant_id obligatorio) y el INSERT global nunca podía ejecutarse.


def downgrade() -> None:
    op.alter_column(
        "hr_workers", "dni",
        existing_type=sa.String(12),
        type_=sa.String(8),
        existing_nullable=False,
    )
    op.alter_column(
        "hr_workers", "sueldo_pactado",
        existing_type=sa.Numeric(18, 0),
        type_=sa.Numeric(18, 2),
        existing_nullable=False,
    )
