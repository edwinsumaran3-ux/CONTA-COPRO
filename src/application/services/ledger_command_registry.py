"""
The Ledger Engine - Command Routing by Module
Mapeo de triggers (botones/eventos) con instrucciones expertas
"""

from __future__ import annotations

from enum import Enum
from typing import Callable

from pydantic import BaseModel


class ModuleCommand(str, Enum):
    """Comandos disponibles por módulo"""
    INGRESO_GASTO = "ingreso_gasto"
    TRAMITE_BANCARIO = "tramite_bancario"
    DOCUMENTO_LEGAL = "documento_legal"
    ANTICIPO = "anticipo"
    DEVOLUCION = "devolucion"
    RETENCION = "retencion"
    AJUSTE_CIERRE = "ajuste_cierre"


class CommandDescriptor(BaseModel):
    """Descriptor de comando con instrucción y documentación base"""
    comando: ModuleCommand
    label_ui: str
    instruccion_ai: str
    documentos_base: list[str]
    validaciones_requeridas: list[str]
    cuenta_por_defecto: str | None = None


MODULE_COMMANDS_REGISTRY: dict[ModuleCommand, CommandDescriptor] = {
    ModuleCommand.INGRESO_GASTO: CommandDescriptor(
        comando=ModuleCommand.INGRESO_GASTO,
        label_ui="Ingreso de Gasto",
        instruccion_ai=(
            "Analiza documento (PDF/XML/Foto). "
            "1. Valida estructura XML si aplica. "
            "2. Detecta IVA al 19% si es factura. "
            "3. Extrae NIT proveedor y verifica en DIAN. "
            "4. Clasifica tipo de gasto (clase 6) y asigna centro de costo. "
            "5. Genera asiento doble entrada (Gasto | IVA | CxP). "
            "6. Aplica Regla de Oro: gasto clase 6 → destino clase 9 automático. "
            "7. Valida Principio de Causalidad (art. 107 Estatuto Tributario). "
            "Output: JSON LedgerEngine con asientos, destinos y compliance check."
        ),
        documentos_base=[
            "Estatuto Tributario (E.T.)",
            "Plan Unico de Cuentas (PUC)",
            "NIC 2 (Inventarios)",
            "Reglamento Comprobantes de Pago",
        ],
        validaciones_requeridas=[
            "iva_19_percent_detectado",
            "proveedor_nit_verificado_dian",
            "centro_costo_asignado",
            "causalidad_principio_cumple",
            "double_entry_balanceado",
        ],
        cuenta_por_defecto="143505",
    ),
    ModuleCommand.TRAMITE_BANCARIO: CommandDescriptor(
        comando=ModuleCommand.TRAMITE_BANCARIO,
        label_ui="Trámite Bancario",
        instruccion_ai=(
            "Procesa comprobante de pago bancario. "
            "1. Extrae datos del voucher/comprobante (referencia, monto, fecha). "
            "2. Busca factura pendiente (CxP) que coincida con referencia y monto. "
            "3. Valida bancarización: si supera 10 UVT (~$535.060 COP), requiere medio de pago bancario. "
            "4. Verifica código de operación y trazabilidad bancaria. "
            "5. Genera asiento de pago: Bancos (1110) contra Proveedores nacionales (220505). "
            "6. Si hay retención, registra en cuenta correspondiente (236705 retefuente, 24084 ReteIVA, 236805 ReteICA). "
            "Output: JSON LedgerEngine con líneas de pago conciliadas y alertas de inconsistencia."
        ),
        documentos_base=[
            "Estatuto Tributario arts. 831 y 771-2 (medios de pago)",
            "Ley 454 de 1998 (títulos valores y cheques)",
            "Circular Reglamentaria Banco de la República",
        ],
        validaciones_requeridas=[
            "bancarizacion_validada",
            "voucher_extraido_correctamente",
            "factura_pendiente_identificada",
            "codigo_operacion_verificado",
            "no_reconciliacion_mismatch",
        ],
        cuenta_por_defecto="1110",
    ),
    ModuleCommand.DOCUMENTO_LEGAL: CommandDescriptor(
        comando=ModuleCommand.DOCUMENTO_LEGAL,
        label_ui="Documento Legal",
        instruccion_ai=(
            "Analiza requerimiento de autoridad (DIAN, Ministerio del Trabajo, municipal). "
            "1. Identifica tipo de requerimiento (audit, multa, liquidación, etc). "
            "2. Extrae plazo de respuesta y requisitos legales. "
            "3. Consulta base de conocimiento legal (Estatuto Tributario, CST, CPACA). "
            "4. Redacta carta de respuesta formal con citas de artículos y plazos. "
            "5. Sugiere documentación a adjuntar. "
            "Output: JSON con draft de carta descargo, plazos y recomendaciones."
        ),
        documentos_base=[
            "Estatuto Tributario (parte procedimental)",
            "CPACA - Ley 1437 de 2011",
            "Código Sustantivo del Trabajo (CST)",
            "Guía de Infracciones y Sanciones DIAN",
        ],
        validaciones_requeridas=[
            "requerimiento_tipo_identificado",
            "plazo_respuesta_extraido",
            "base_legal_aplicable_identificada",
            "carta_con_citas_articulos",
        ],
        cuenta_por_defecto=None,
    ),
    ModuleCommand.ANTICIPO: CommandDescriptor(
        comando=ModuleCommand.ANTICIPO,
        label_ui="Anticipo",
        instruccion_ai=(
            "Registra adelanto de pago sin factura aún. "
            "1. IMPORTANTE: NO registrar en gasto (clase 6). "
            "2. Registrar en cuenta de Anticipo (1330 si entregas; 2705 si recibes). "
            "3. Crear control de seguimiento para facturas futuras. "
            "4. Cuando llegue la factura, descontar del anticipo y completar el ciclo. "
            "5. Validar que el monto total de anticipos no supere umbral de provisión. "
            "Output: JSON con asiento en cuenta 1330/2705 y nota de trazabilidad."
        ),
        documentos_base=[
            "NIC 1 (Presentación de Estados Financieros)",
            "PUC (Cuentas Corrientes)",
            "NIIF 15 (Ingresos de Actividades Ordinarias)",
        ],
        validaciones_requeridas=[
            "no_registrado_como_gasto",
            "anticipo_en_cuenta_1330_o_2705",
            "control_factura_futura_creado",
            "double_entry_balanceado",
        ],
        cuenta_por_defecto="1330",
    ),
    ModuleCommand.DEVOLUCION: CommandDescriptor(
        comando=ModuleCommand.DEVOLUCION,
        label_ui="Devolución",
        instruccion_ai=(
            "Procesa devolución de mercadería o cancelación de compra. "
            "1. Identifica factura o documento original. "
            "2. Genera Nota de Crédito (NC) o Nota de Débito (ND) según corresponda. "
            "3. Revierte asiento original manteniendo trazabilidad. "
            "4. Si hay impuestos (IVA), aplica reversión correcta. "
            "5. Actualiza stock si aplica (cuenta 1435). "
            "Output: JSON con asiento de reversión y NC/ND generada."
        ),
        documentos_base=[
            "NIC 18 / NIIF 15 (Ingresos)",
            "PUC (Notas de Crédito/Débito)",
            "Resolucion DIAN de Facturacion Electronica",
        ],
        validaciones_requeridas=[
            "documento_original_identificado",
            "nota_credito_debito_tipo_correcto",
            "revercion_mantiene_trazabilidad",
            "iva_reversado_correctamente",
        ],
        cuenta_por_defecto=None,
    ),
    ModuleCommand.RETENCION: CommandDescriptor(
        comando=ModuleCommand.RETENCION,
        label_ui="Retención",
        instruccion_ai=(
            "Registra retención de IVA, renta o autorretención. "
            "1. Identifica tipo de retención (IVA, LIR, honorarios). "
            "2. Si es IVA: calcula sobre venta, aplica cuenta 24084 (IVA retenciones). "
            "3. Si es LIR: aplica según tabla de tasas, registra en pasivo. "
            "4. Si es honorariosegoría (honorarios): aplica 10% cuando el pago sea >= 4 UVT (art. 392 E.T.). "
            "5. Genera orden de pago/declaración a DIAN. "
            "Output: JSON con asiento de retención y calendario de pago a DIAN."
        ),
        documentos_base=[
            "Estatuto Tributario (arts. 392-408)",
            "Estatuto Tributario (IVA) e Impoconsumo",
            "PUC (Retenciones)",
        ],
        validaciones_requeridas=[
            "tipo_retencion_identificado",
            "tasa_correcta_aplicada",
            "cuenta_retencion_correcta",
            "orden_pago_dian_programada",
        ],
        cuenta_por_defecto="24084",
    ),
    ModuleCommand.AJUSTE_CIERRE: CommandDescriptor(
        comando=ModuleCommand.AJUSTE_CIERRE,
        label_ui="Ajuste de Cierre",
        instruccion_ai=(
            "Genera asientos de ajuste para cierre de período (mes/año). "
            "1. Diferencia de cambio (USD): gasto 5210 / ingreso 4210 (Diferencia en cambio). "
            "2. Cobranza dudosa (CxC): provisiona en cuenta 1399 (Estimación deudas incobrables). "
            "3. Depreciación de activos fijos (gasto 5160 / acumulada 1592). "
            "4. Provisión de vacaciones, CESANTIAS, primas de servicios (pasivos clase 26: 2605-2630). "
            "5. Cierre de cuentas de orden (clase 9). "
            "6. Valida que Activo = Pasivo + Patrimonio en balance de comprobación. "
            "Output: JSON con todos los asientos de ajuste y balance verificado."
        ),
        documentos_base=[
            "NIC 1 (Presentación)",
            "NIC 16 (Propiedad, Planta y Equipo)",
            "NIC 37 (Provisiones)",
            "PUC (Cuentas de Ajuste)",
        ],
        validaciones_requeridas=[
            "diferencia_cambio_calculada",
            "cobranza_dudosa_provisionada",
            "depreciacion_actualizada",
            "provisiones_laborales_incluidas",
            "balance_comprobacion_cuadra",
        ],
        cuenta_por_defecto=None,
    ),
}


def get_command_descriptor(cmd: ModuleCommand) -> CommandDescriptor:
    """Obtiene descriptor de comando"""
    return MODULE_COMMANDS_REGISTRY.get(cmd)


def get_all_commands() -> dict[str, CommandDescriptor]:
    """Retorna todos los comandos disponibles formateados para UI"""
    return {
        cmd.value: descriptor
        for cmd, descriptor in MODULE_COMMANDS_REGISTRY.items()
    }
