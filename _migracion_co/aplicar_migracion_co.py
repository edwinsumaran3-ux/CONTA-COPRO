"""Transformador masivo Peru -> Colombia para CONTA_PRO.

Aplica reemplazos ordenados (de mas especifico a mas generico) sobre
archivos .py/.ts/.tsx/.js/.json/.sql de src/, frontend/src/, scripts/,
tests/, alembic/, migrations/. Excluye backups y node_modules.

Soporta dos tipos de regla:
  - Subcadena literal:  ("texto_viejo", "texto_nuevo")
  - Expresion regular:  ("re:patron", "reemplazo")

Uso: python _migracion_co/aplicar_migracion_co.py [--dry-run]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ["src", "frontend/src", "scripts", "tests", "alembic", "migrations"]
EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".json", ".sql"}
EXCLUDE = re.compile(r"node_modules|backups|backup_|_nuevo_temp|fix_v\d|patch_|\.bak$|dist/|build/|\.min\.")

BS = chr(92)  # barra invertida

# ── Reemplazos por subcadena literal (orden importa) ─────────────────────────
REPLACEMENTS: list[tuple[str, str]] = [
    # Modulos y clases
    ("src.application.services.sunat_realtime_verifier", "src.application.services.colombia_realtime_verifier"),
    ("from src.data.pcge import PCGE_ACCOUNTS", "from src.data.puc import PUC_ACCOUNTS"),
    ("from src.infrastructure.adapters.sunat.ple_generator import LibroDiarioGenerator", "from src.infrastructure.adapters.dian.books_export import LibroDiarioGenerator"),
    ("SunatRealtimeVerifier", "ColombiaRealtimeVerifier"),
    ("SunatDocumentReference", "DianDocumentReference"),
    ("SunatRealtimeResult", "ColombiaRealtimeResult"),
    ("SunatSubmission", "DianSubmission"),
    ("sunat_submissions", "dian_submissions"),
    ("normalize_sunat_text", "normalize_text"),
    ("CdrParser", "CudParser"),
    ("parse_cdr", "parse_cud"),
    ("cdr_parser", "cud_parser"),
    ("cdr_status", "cud_status"),
    ("cdr_code", "cud_code"),
    ("cdr_description", "cud_description"),
    ("SunatOutboxWorker", "DianOutboxWorker"),
    ("SunatClient", "DianClient"),
    ("sunat_worker", "dian_worker"),
    ("sunat_client", "dian_client"),
    ("process_sunat_outbox", "process_dian_outbox"),
    ("books_submit_sunat", "books_submit_dian"),
    ("submit-sunat", "submit-dian"),
    ("sign_sunat", "sign_dian"),
    ("sunat_result", "dian_result"),

    # Settings / variables de entorno
    ("sunat_ruc_lookup_url", "dian_nit_lookup_url"),
    ("sunat_cpe_lookup_url", "dian_cufe_validation_url"),
    ("sunat_lookup_token", "dian_lookup_token"),
    ("sunat_realtime_guard_enabled", "dian_realtime_guard_enabled"),
    ("sunat_guard_block_on_unavailable", "dian_guard_block_on_unavailable"),
    ("sunat_realtime_timeout_seconds", "dian_realtime_timeout_seconds"),
    ("sunat_ose_endpoint", "dian_habilitacion_endpoint"),
    ("sunat_pse_endpoint", "dian_produccion_endpoint"),
    ("sunat_endpoint", "dian_endpoint"),
    ("sunat_sol_password", "dian_software_pin"),
    ("sunat_sol_user", "dian_software_id"),
    ("sunat_xsd_dir", "dian_xsd_dir"),
    ("sunat_ruc", "dian_nit"),
    ("SUNAT_RUC_LOOKUP_URL", "DIAN_NIT_LOOKUP_URL"),
    ("SUNAT_CPE_LOOKUP_URL", "DIAN_CUFE_VALIDATION_URL"),
    ("SUNAT_ENDPOINT", "DIAN_ENDPOINT"),
    ("SUNAT_SOL_PASSWORD", "DIAN_SOFTWARE_PIN"),
    ("SUNAT_SOL_USER", "DIAN_SOFTWARE_ID"),
    ("SUNAT_XSD_DIR", "DIAN_XSD_DIR"),
    ("SUNAT_RUC", "DIAN_NIT"),
    ("sunat_environment", "dian_environment"),
    ("sunat_env", "dian_env"),

    # Identificadores SUNAT genericos
    ("sunat_validation", "dian_validation"),
    ("sunat_status", "dian_status"),
    ("sunat_verifier", "dian_verifier"),
    ("sunat_enabled", "dian_enabled"),
    ("sunat_ruc_cpe_lookup", "rues_and_dian_document"),
    ("sunat_ruc_lookup", "rues_lookup"),
    ("SUNAT_RUC_PRESENT", "DIAN_NIT_PRESENT"),
    ("SUNAT_RUC_FORMAT", "DIAN_NIT_FORMAT"),
    ("SUNAT_RUC_ACTIVE", "DIAN_NIT_ACTIVE"),
    ("SUNAT_RUC_HABIDO", "DIAN_TAX_REGIME"),
    ("SUNAT_DOCUMENT_ACTIVE", "DIAN_DOCUMENT_ACTIVE"),
    ("SUNAT_REALTIME_AVAILABLE", "DIAN_REALTIME_AVAILABLE"),
    ("SUNAT_ANNULMENT_WINDOW", "DIAN_CORRECTION_WINDOW"),
    ("SUNAT_", "DIAN_"),
    ("sunat.invoice.post", "dian.invoice.post"),
    ("sunat.credit_note.draft", "dian.credit_note.draft"),
    ("sunat.submission.", "dian.submission."),
    ('"queue": "sunat"', '"queue": "dian"'),
    ("Sunat", "Dian"),
    ("SUNAT", "DIAN"),
    ("sunat", "dian"),

    # RUC -> NIT (especificos primero)
    ("company_ruc", "company_nit"),
    ("customer_ruc", "customer_nit"),
    ("supplier_ruc", "supplier_nit"),
    ("partner_ruc", "partner_nit"),
    ("ruc_proveedor", "nit_proveedor"),
    ("ruc_cliente", "nit_cliente"),
    ("emisor_ruc", "emisor_nit"),
    ("receptor_ruc", "receptor_nit"),
    ("supplierRuc", "supplierNit"),
    ("customerRuc", "customerNit"),
    ("transportistaRuc", "transportistaNit"),
    ("destinatarioRuc", "destinatarioNit"),
    ("conductorDni", "conductorCedula"),
    ("ERROR_RUC", "ERROR_NIT"),
    ("RUC_EMPRESA", "NIT_EMPRESA"),
    ("ruc habido/activo", "NIT activo"),
    ("RUC habido/activo", "NIT activo"),
    ("RUC valido", "NIT valido"),
    ("RUC invalido", "NIT invalido"),
    ("RUC no enviado", "NIT no enviado"),
    ("debe tener 11 digitos", "debe incluir digito de verificacion"),
    ("Sin RUC válido de 11 dígitos", "Sin NIT valido con digito de verificacion"),
    ("SIN_RUC", "SIN_NIT"),

    # Moneda e impuestos
    ('"PEN"', '"COP"'),
    ("'PEN'", "'COP'"),
    ("PEN|USD", "COP|USD"),
    ("PEN o USD", "COP o USD"),
    ("threshold_pen", "threshold_cop"),
    ("monto_threshold_pen", "monto_threshold_cop"),
    ("Limite PEN", "Limite COP"),
    ("~5,000 PEN en 2026", "~$53.506.000 COP (UVT 2026)"),
    ('Decimal("0.1525")', 'Decimal("0.19")'),
    ('Decimal("1.18")', 'Decimal("1.19")'),
    ('Decimal("0.18")', 'Decimal("0.19")'),
    ("igv_credito_fiscal", "iva_credito_fiscal"),
    ("igv_amount", "iva_amount"),
    ("igv_credit", "iva_credit"),
    ("igv_included", "iva_included"),
    ("printed_igv", "printed_iva"),
    ("expected_igv", "expected_iva"),
    ("output_igv", "output_iva"),
    ("input_igv", "input_iva"),
    ("igv_payable", "iva_payable"),
    ("IGV credito fiscal", "IVA credito fiscal"),
    ("IGV sujeto a revision", "IVA sujeto a revision"),
    ("no afecto al IGV", "no afecto al IVA"),
    ("afecto al IGV", "afecto al IVA"),
    ("genera nuevo IGV", "genera nuevo IVA"),
    ("No genera nuevo IGV", "No genera nuevo IVA"),
    ("NO genera nuevo IGV", "NO genera nuevo IVA"),
    ("no genera IGV", "no genera IVA"),
    ("base imponible del IGV", "base gravable del IVA"),
    ("IGV declarado", "IVA declarado"),
    ("IGV corregido", "IVA corregido"),
    ("IGV eliminado", "IVA eliminado"),
    ("IGV esta separado", "IVA esta separado"),
    ("El IGV no va en items", "El IVA no va en items"),
    ("El IGV no debe aparecer", "El IVA no debe aparecer"),
    ("separar el IGV", "separar el IVA"),
    ("usar ese IGV", "usar ese IVA"),
    ("convertir diferencias de IGV", "convertir diferencias de IVA"),
    ("IGV 18%", "IVA 19%"),
    ("IGV de compras", "IVA de compras"),
    ("IGV: separar", "IVA: separar"),
    ("verificar IGV 18%", "verificar IVA 19%"),
    # Cuentas PCGE -> PUC (especificas antes que genericas)
    ("421201", "238005"),
    ("40111", "240805"),
    ("4212", "220505"),
    ("659101", "519595"),
    ("759901", "429595"),
    ("7011", "4135"),
    ("1212", "130505"),
    ("4011", "2408"),
    ("6311", "513595"),
    ("6011", "143505"),
    ("6343", "514505"),

    # Conceptos tributarios peruanos -> colombianos
    ("detraccion_amount", "rete_fuente_amount"),
    ("percepcion_amount", "rete_iva_amount"),
    ("retencion_amount", "rete_ica_amount"),
    ("DetraccionModel", "RetencionModel"),
    ("PercepcionModel", "ReteIvaModel"),
    ("DetraccionStatus", "RetencionStatus"),
    ("DetraccionValidation", "RetencionValidation"),
    ("_check_detraccion", "_check_retencion"),
    ("monto_detraccion", "monto_retencion"),
    ("detraccion_table", "retencion_table"),
    ("Sistema de Detracciones (SPOT)", "Regimen colombiano de retenciones"),
    ("servicios sujetos al SPOT", "servicios sujetos a retencion"),
    ("Tabla de servicios y tasas de detraccion", "Tabla de conceptos y tarifas de retencion"),
    ("Tabla simplificada de detracciones por tipo de servicio", "Tabla simplificada de retenciones por tipo de servicio"),
    ("Servicio no esta en SPOT", "Servicio sin regimen de retencion aplicable"),
    ("Registrar detraccion", "Registrar retencion"),
    ("en cuenta 104 (Detracciones)", "en cuenta 236705 (Retencion en la fuente por pagar)"),
    ("DETRACTION", "RETE_FUENTE"),
    ("PERCEPTION", "RETE_IVA"),
    ("WITHHOLDING", "RETE_ICA"),
    ("DETRACCION", "RETE_FUENTE"),
    ("PERCEPCION", "RETE_IVA"),
    ("Detraccion", "Retencion"),
    ("Percepcion", "ReteIva"),
    ("detraccion", "rete_fuente"),
    ("percepcion", "rete_iva"),

    # Campos contables legado
    ("tipo_cambio", "tasa_cambio"),
    ("debe_mn", "debito_base"),
    ("haber_mn", "haber_base"),
    ("comp_tipo", "documento_tipo"),
    ("comp_fecha_emision", "documento_fecha_emision"),
    ("comp_fecha_vencimiento", "documento_fecha_vencimiento"),

    # Plan contable
    ("PCGEAccountClass", "PUCAccountClass"),
    ("validaciones_pcge", "validaciones_puc"),
    ("_validate_against_pcge", "_validate_against_puc"),
    ("_normalize_lines_to_pcge", "_normalize_lines_to_puc"),
    ("_pcge_account_name", "_puc_account_name"),
    ("PCGE_RULE_LIBRARY", "PUC_RULE_LIBRARY"),
    ("BIBLIOTECA PCGE/CRITERIOS BASE", "BIBLIOTECA PUC/CRITERIOS BASE"),
    ("seed-pcge", "seed-puc"),
    ("SeedPcgeRequest", "SeedPucRequest"),
    ("seed_pcge_accounts", "seed_puc_accounts"),
    ("/pcge/", "/puc/"),
    ("get_pcge_inventario", "get_puc_inventario"),
    ("get_pcge_gasto", "get_puc_gasto"),
    ("Plan Contable General Empresarial (PCGE)", "Plan Unico de Cuentas (PUC)"),
    ("plan contable PCGE", "plan contable PUC"),
    ("Alineado PCGE", "Alineado PUC"),
    ("Clasificacion PCGE", "Clasificacion PUC"),
    ("cuenta PCGE", "cuenta PUC"),
    ("codigo contable PCGE", "codigo contable PUC"),
    ("contra PCGE", "contra PUC"),
    ("Cuentas PCGE", "Cuentas PUC"),
    ("cuentas PCGE", "cuentas PUC"),
    ("PCGE", "PUC"),
    ("pcge", "puc"),

    # Nomina / laboral
    ("direccion_reniec", "direccion_registraduria"),
    ("reniec_address", "registraduria_address"),
    ("reniec_resp", "registraduria_resp"),
    ("reniec_data", "registraduria_data"),
    ("reniec_checked", "registraduria_checked"),
    ("RENIEC/SUNAT", "REGISTRADURIA/RUES"),
    ("Endpoint RENIEC", "Endpoint REGISTRADURIA"),
    ("Servicio RENIEC", "Servicio REGISTRADURIA"),
    ("datos de Reniec", "datos de la Registraduria"),
    ("RENIEC", "REGISTRADURIA"),
    ("Reniec", "Registraduria"),
    ("reniec", "registraduria"),
    ("EsSalud", "EPS"),
    ("Essalud", "EPS"),
    ("essalud", "aporte_salud"),
    ("monto_cts", "monto_cesantias"),
    ("CTS por pagar", "Cesantias por pagar"),
    ("Compensacion por tiempo de servicios (CTS)", "Provision de cesantias"),
    ("monto_gratificacion", "monto_prima_servicios"),
    ("Gratificaciones por pagar", "Primas de servicios por pagar"),
    ("Gratificaciones", "Primas de servicios"),
    ("gratificaciones", "primas de servicios"),
    ("uit_2026 = Decimal(" + '"' + "5350" + '"' + ")", "uvt_2026 = Decimal(" + '"' + "53506" + '"' + ")"),
    ("self.uit", "self.uvt"),
    ("supera UIT", "supera UVT"),
    ("AFP Integra", "Porvenir"),
    ("AFP Prima", "Proteccion"),
    ("AFP Profuturo", "Colfondos"),
    ("AFP Habitat", "Skandia"),
    ("Administradoras de fondos de pensiones (AFP)", "Fondos de pensiones (RAIS)"),
    ("AFP / ONP por pagar", "Fondo de pensiones por pagar"),
    ("afp_total", "pension_total"),
    ('"afp"', '"pension"'),
    ("Renta de quinta categoría", "Retención en la fuente por pagos laborales"),
    ("quinta categor", "pagos laborales"),
    ("cuarta categor", "honorarios"),
    ("4ta cat", "honorarios"),
    ("5ta cat", "pagos laborales"),
    ("RetencionCuartaCategoria", "RetencionHonorarios"),
    ("retension_4ta_cat", "retension_honorarios"),
    ("retencion_4ta", "retencion_honorarios"),
    ("laboral_peru", "laboral_colombia"),
    ("Contrato laboral peru", "Contrato laboral Colombia"),
    ("MTPE", "Ministerio del Trabajo"),
    ("DL_728", "CST"),
    ("Ley de Lucha contra Evasión", "Estatuto Tributario art. 109"),
    ("Ley para la Lucha contra la Evasión y para la Formalización de la Economía", "Estatuto Tributario (limites de pagos en efectivo)"),
    ("- Limite PEN: S/ 2,000", "- Limite COP: $ 10.000.000 (art. 109 ET)"),
    ("- Límite USD: $ 500", "- Validar adicionalmente regla de 80 UVT del art. 109 ET"),
    ("S/ 2,000", "$ 10.000.000"),
    ("S/ ", "$ "),
    ("S/{", "${"),
    ("CCI", "cuenta bancaria"),

    # Libros / reportes
    ("ple_generator", "libros_generator"),
    ("sire_rvie", "radian"),
    ("voided_documents", "notas_credito_debito"),
    ("summary_documents", "documentos_resumen"),
    ("sales_purchase_registers", "registros_ventas_compras"),
]

# ── Reemplazos por expresion regular (seguros por limites de palabra) ────────
REGEX_REPLACEMENTS: list[tuple[str, str]] = [
    (BS + "bSunat" + BS + "b", "Dian"),
    (BS + "bSUNAT" + BS + "b", "DIAN"),
    (BS + "bsunat" + BS + "b", "dian"),
    (BS + "bRUC" + BS + "b", "NIT"),
    (BS + "bruc" + BS + "b", "nit"),
    (BS + "bIGV" + BS + "b", "IVA"),
    (BS + "bigv" + BS + "b", "iva"),
    (BS + "bPEN" + BS + "b", "COP"),
    (BS + "bpen" + BS + "b", "cop"),
    (BS + "bCTS" + BS + "b", "CESANTIAS"),
    (BS + "bcts" + BS + "b", "cesantias"),
    (BS + "bUIT" + BS + "b", "UVT"),
    (BS + "buit" + BS + "b", "uvt"),
    (BS + "bONP" + BS + "b", "COLPENSIONES"),
    (BS + "bAFP" + BS + "b", "FONDO_PENSIONES"),
    (BS + "bDNI" + BS + "b", "CEDULA"),
    (BS + "bdni" + BS + "b", "cedula"),
    (BS + "bEsSalud" + BS + "b", "EPS"),
    (BS + "bEssalud" + BS + "b", "EPS"),
    (BS + "bessalud" + BS + "b", "aporte_salud"),
    (BS + "bRENIEC" + BS + "b", "REGISTRADURIA"),
    (BS + "bReniec" + BS + "b", "Registraduria"),
    (BS + "breniec" + BS + "b", "registraduria"),
    (BS + "bGratificaciones" + BS + "b", "Primas_de_servicios"),
    (BS + "bgratificaciones" + BS + "b", "primas_de_servicios"),
    (BS + "bGratificacion" + BS + "b", "Prima_de_servicios"),
    (BS + "bgratificacion" + BS + "b", "prima_servicios"),
    (BS + "bPCGE" + BS + "b", "PUC"),
    (BS + "bpcge" + BS + "b", "puc"),
    (BS + "bPLE" + BS + "b", "FORMATO_DIAN"),
    (BS + "bple" + BS + "b", "formato_dian"),
    (BS + "bSIRE" + BS + "b", "RADIAN"),
    (BS + "bsire" + BS + "b", "radian"),
    (BS + "bRVIE" + BS + "b", "RADIAN"),
    (BS + "brvie" + BS + "b", "radian"),
    (BS + "bperuano" + BS + "b", "colombiano"),
    (BS + "bPeru" + BS + "b", "Colombia"),
    (BS + "bPERU" + BS + "b", "COLOMBIA"),
    (BS + "bperu" + BS + "b", "colombia"),
]

PY_ONLY_REGEX: list[tuple[str, str]] = [
    (BS + "bOperacion gravada" + BS + "b", "Operacion gravada con IVA"),
]


def iter_files() -> list[Path]:
    files: list[Path] = []
    for d in SCAN_DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in EXTENSIONS:
                continue
            rel = p.relative_to(ROOT).as_posix()
            if EXCLUDE.search(rel):
                continue
            files.append(p)
    return files


def apply_rules(text: str, rules: list[tuple[str, str]]) -> tuple[str, int]:
    count = 0
    for old, new in rules:
        if old.startswith("re:"):
            text, n = re.subn(old[3:], new, text)
            count += n
        elif old in text:
            n = text.count(old)
            text = text.replace(old, new)
            count += n
    return text, count


def main() -> None:
    dry_run = "--dry-run" in sys.argv
    files = iter_files()
    print("Archivos a procesar: %d" % len(files))
    total_changes = 0
    touched: list[tuple[str, int]] = []

    for f in files:
        try:
            original = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        text, count = apply_rules(original, REPLACEMENTS)
        text, n = apply_rules(text, REGEX_REPLACEMENTS)
        count += n
        if f.suffix.lower() == ".py":
            text, n = apply_rules(text, PY_ONLY_REGEX)
            count += n
        if count and text != original:
            total_changes += count
            touched.append((f.relative_to(ROOT).as_posix(), count))
            if not dry_run:
                f.write_text(text, encoding="utf-8")

    touched.sort(key=lambda x: -x[1])
    print()
    print("Total de reemplazos: %d en %d archivos" % (total_changes, len(touched)))
    for rel, n in touched[:80]:
        print("%5d  %s" % (n, rel))
    if len(touched) > 80:
        print("... y %d archivos mas" % (len(touched) - 80))


if __name__ == "__main__":
    main()