"""Migracion Colombia: renombra columnas y tablas con nomenclatura peruana
a la nomenclatura colombiana (DIAN / PUC).

Cambios:
  tenants.ruc                          -> nit
  companies.ruc                        -> nit
  companies.sunat_environment          -> dian_environment
  journal_entries.tipo_cambio          -> tasa_cambio
  journal_lines.tipo_cambio            -> tasa_cambio
  journal_lines.debe_mn                -> debito_base
  journal_lines.haber_mn               -> haber_base
  journal_lines.comp_tipo              -> documento_tipo
  journal_lines.comp_fecha_emision     -> documento_fecha_emision
  journal_lines.comp_fecha_vencimiento -> documento_fecha_vencimiento
  journal_lines.partner_ruc            -> partner_nit
  financial_documents.detraccion_amount -> rete_fuente_amount
  financial_documents.percepcion_amount -> rete_iva_amount
  financial_documents.retencion_amount  -> rete_ica_amount
  financial_documents.sunat_status      -> dian_status
  financial_documents.cdr_status        -> cud_status
  financial_documents.cdr_description   -> cud_description
  tax_determinations.output_igv         -> output_iva
  tax_determinations.input_igv          -> input_iva
  tax_determinations.igv_payable        -> iva_payable
  tax_determinations.detracciones       -> rete_fuente
  tax_determinations.percepciones       -> rete_iva
  tax_determinations.retenciones        -> rete_ica
  sunat_submissions|tax_submissions     -> dian_submissions (tabla)
    .cdr_code                           -> cud_code
    .cdr_description                    -> cud_description
  hr_workers.dni                        -> documento_identidad

Cada renombrado es idempotente: solo se ejecuta si la columna antigua existe.
revision: 014_colombia_schema_rename
"""
from alembic import op

revision = "014_colombia_schema_rename"
down_revision = "013_add_system_user"
branch_labels = None
depends_on = None


def _column_exists(table: str, column: str) -> bool:
    result = op.get_bind().execute(
        op.inline_literal("SELECT 1").text if False else __import__("sqlalchemy").text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = :t AND column_name = :c"
        ),
        {"t": table, "c": column},
    )
    return result.first() is not None


def _table_exists(table: str) -> bool:
    result = op.get_bind().execute(
        __import__("sqlalchemy").text(
            "SELECT 1 FROM information_schema.tables WHERE table_name = :t"
        ),
        {"t": table},
    )
    return result.first() is not None


def _rename_column(table: str, old: str, new: str) -> None:
    if _column_exists(table, old) and not _column_exists(table, new):
        op.execute(f'ALTER TABLE {table} RENAME COLUMN {old} TO {new}')


def upgrade():
    # Tabla de envios DIAN (antes sunat_submissions / tax_submissions)
    if not _table_exists("dian_submissions"):
        if _table_exists("sunat_submissions"):
            op.execute("ALTER TABLE sunat_submissions RENAME TO dian_submissions")
        elif _table_exists("tax_submissions"):
            op.execute("ALTER TABLE tax_submissions RENAME TO dian_submissions")
    _rename_column("dian_submissions", "cdr_code", "cud_code")
    _rename_column("dian_submissions", "cdr_description", "cud_description")

    # Identificacion tributaria
    _rename_column("tenants", "ruc", "nit")
    _rename_column("companies", "ruc", "nit")
    _rename_column("companies", "sunat_environment", "dian_environment")

    # Libro diario
    _rename_column("journal_entries", "tipo_cambio", "tasa_cambio")
    _rename_column("journal_lines", "tipo_cambio", "tasa_cambio")
    _rename_column("journal_lines", "debe_mn", "debito_base")
    _rename_column("journal_lines", "haber_mn", "haber_base")
    _rename_column("journal_lines", "comp_tipo", "documento_tipo")
    _rename_column("journal_lines", "comp_fecha_emision", "documento_fecha_emision")
    _rename_column("journal_lines", "comp_fecha_vencimiento", "documento_fecha_vencimiento")
    _rename_column("journal_lines", "partner_ruc", "partner_nit")

    # Documentos financieros y retenciones colombianas
    _rename_column("financial_documents", "detraccion_amount", "rete_fuente_amount")
    _rename_column("financial_documents", "percepcion_amount", "rete_iva_amount")
    _rename_column("financial_documents", "retencion_amount", "rete_ica_amount")
    _rename_column("financial_documents", "sunat_status", "dian_status")
    _rename_column("financial_documents", "cdr_status", "cud_status")
    _rename_column("financial_documents", "cdr_description", "cud_description")

    # Liquidacion tributaria
    _rename_column("tax_determinations", "output_igv", "output_iva")
    _rename_column("tax_determinations", "input_igv", "input_iva")
    _rename_column("tax_determinations", "igv_payable", "iva_payable")
    _rename_column("tax_determinations", "detracciones", "rete_fuente")
    _rename_column("tax_determinations", "percepciones", "rete_iva")
    _rename_column("tax_determinations", "retenciones", "rete_ica")

    # RRHH: cedula de ciudadania
    _rename_column("hr_workers", "dni", "documento_identidad")


def downgrade():
    _rename_column("hr_workers", "documento_identidad", "dni")

    _rename_column("tax_determinations", "rete_ica", "retenciones")
    _rename_column("tax_determinations", "rete_iva", "percepciones")
    _rename_column("tax_determinations", "rete_fuente", "detracciones")
    _rename_column("tax_determinations", "iva_payable", "igv_payable")
    _rename_column("tax_determinations", "input_iva", "input_igv")
    _rename_column("tax_determinations", "output_iva", "output_igv")

    _rename_column("financial_documents", "cud_description", "cdr_description")
    _rename_column("financial_documents", "cud_status", "cdr_status")
    _rename_column("financial_documents", "dian_status", "sunat_status")
    _rename_column("financial_documents", "rete_ica_amount", "retencion_amount")
    _rename_column("financial_documents", "rete_iva_amount", "percepcion_amount")
    _rename_column("financial_documents", "rete_fuente_amount", "detraccion_amount")

    _rename_column("journal_lines", "partner_nit", "partner_ruc")
    _rename_column("journal_lines", "documento_fecha_vencimiento", "comp_fecha_vencimiento")
    _rename_column("journal_lines", "documento_fecha_emision", "comp_fecha_emision")
    _rename_column("journal_lines", "documento_tipo", "comp_tipo")
    _rename_column("journal_lines", "haber_base", "haber_mn")
    _rename_column("journal_lines", "debito_base", "debe_mn")
    _rename_column("journal_lines", "tasa_cambio", "tipo_cambio")
    _rename_column("journal_entries", "tasa_cambio", "tipo_cambio")

    _rename_column("companies", "dian_environment", "sunat_environment")
    _rename_column("companies", "nit", "ruc")
    _rename_column("tenants", "nit", "ruc")

    _rename_column("dian_submissions", "cud_description", "cdr_description")
    _rename_column("dian_submissions", "cud_code", "cdr_code")
    if _table_exists("dian_submissions") and not _table_exists("sunat_submissions"):
        op.execute("ALTER TABLE dian_submissions RENAME TO sunat_submissions")