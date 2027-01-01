import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Button, Field, Input, MessageBar, MessageBarBody, Text } from '@fluentui/react-components';
import { getAuthToken } from '../../utils/authToken';

export type PurchaseFormData = {
  serie: string;
  number: string;
  supplierNit: string;
  subtotal: string;
  iva: string;
  expenseAccount: string;
  costCenter: string;
  /** 'CONTADO' | 'CREDITO'. Default = CONTADO cuando no se indica en la factura. */
  paymentType: 'CONTADO' | 'CREDITO';
  paymentAccount: string;
};

type PurchaseItem = {
  id: string;
  code: string;
  description: string;
  unit: string;
  quantity: string;
  unitPrice: string;
  lineSubtotal: string;
  accountCode: string;
  accountName: string;
  costCenter: string;
  taxTreatment: string;
  aiReason: string;
  aiConfidence: number;
  requiresReview: boolean;
  taxable: boolean;
  ivaAmount: string;
  totalLine: string;
  lineType: AccountingLineType;
  requiresSupport: boolean;
  ivaRate: number;
  /** true cuando la cuenta la puso la IA o el usuario: editar la descripción no la cambia. */
  accountLocked: boolean;
  isInventory: boolean;
  itemClass: string;
  catalogCode: string;
  catalogNat: string;
  catalogRub: string;
  catalogTk: string;
  catalogMatch: boolean;
  gastoAccount: string;
  classificationSource: string;
  deductibility: string;
  ivaCredit: string;
  requiresBancarization: boolean;
  destination: string;
  projectCode: string;
};

type GuideForm = {
  serie: string;
  number: string;
  transferDate: string;
  motivoTraslado: string;
  modalidadTransporte: string;
  pesoBrutoTotal: string;
  numeroBultos: string;
  partidaDireccion: string;
  partidaDane: string;
  llegadaDireccion: string;
  llegadaDane: string;
  transportistaNit: string;
  transportistaRazonSocial: string;
  conductorCedula: string;
  conductorLicencia: string;
  placaVehiculo: string;
};

type AccountingLineType =
  | 'EXPENSE_OR_ASSET'
  | 'TAX'
  | 'PAYABLE'
  | 'ROUNDING'
  | 'PRIOR_BALANCE'
  | 'ADVANCE_PAYMENT'
  | 'LATE_FEE'
  | 'RETE_ICA'
  | 'RETE_FUENTE'
  | 'RETE_IVA';

type ExplicitAccountLine = {
  accountCode: string;
  accountName: string;
  costCenter: string;
  debit: string;
  credit: string;
  lineType: AccountingLineType;
  taxTreatment: string;
  auditNote?: string;
};

export type PurchaseSubmitPayload = {
  form: PurchaseFormData;
  supplierName: string;
  issueDate: string;
  paymentType: 'CONTADO' | 'CREDITO';
  subtotal: string;
  iva: string;
  total: string;
  items: Array<{
    code: string;
    description: string;
    unit: string;
    quantity: string;
    unitPrice: string;
    lineSubtotal: string;
    accountCode: string;
    accountName: string;
    costCenter: string;
    taxTreatment: string;
    aiReason: string;
    aiConfidence: number;
    requiresReview: boolean;
    taxable: boolean;
    ivaAmount: string;
    totalLine: string;
    lineType: AccountingLineType;
    requiresSupport: boolean;
    isInventory: boolean;
    itemClass: string;
    catalogCode: string;
    catalogNat: string;
    catalogRub: string;
    catalogTk: string;
    catalogMatch: boolean;
    gastoAccount: string;
    classificationSource: string;
    deductibility: string;
    ivaCredit: string;
    requiresBancarization: boolean;
    destination: string;
    projectCode: string;
  }>;
  accountLines: Array<{
    accountCode: string;
    accountName: string;
    costCenter: string;
    debit: string;
    credit: string;
    lineType: AccountingLineType;
    taxTreatment: string;
    auditNote?: string;
  }>;
  accountsToUpsert: Array<{
    accountCode: string;
    accountName: string;
    accountClass: string;
    nature: 'DEBIT' | 'CREDIT';
    taxTreatment: string;
    requiresReview: boolean;
  }>;
  costCentersToUpsert: Array<{
    code: string;
    name: string;
    source: 'PURCHASE_FORM' | 'GEMINI' | 'MANUAL';
  }>;
  auditMetadata: {
    source: 'MANUAL' | 'GEMINI';
    selectedFileName: string;
    aiWarnings: string[];
    modifyReason: string;
    modifyDetail: string;
    engineVersion: string;
    totalReadFromDocument?: string;
    reconciliationStatus?: string;
    reconciliationDifference?: string;
    accountingWarnings?: string[];
    taxWarnings?: string[];
    legalWarnings?: string[];
  };
};

type PurchaseFormEnterpriseProps = {
  form: PurchaseFormData;
  onFormChange: (next: PurchaseFormData) => void;
  tenantId?: string;
  onClose: () => void;
  onSubmit: (payload: PurchaseSubmitPayload) => Promise<void> | void;
};

type GeminiPurchaseItem = {
  code?: string;
  description?: string;
  unit?: string;
  quantity?: number | string;
  unit_price?: number | string;
  line_subtotal?: number | string;
  taxable?: boolean;
  iva_amount?: number | string;
  total_line?: number | string;
  line_type?: AccountingLineType | string;
  deductibility?: string;
  iva_credit?: string;
  requires_support?: boolean;
  account_code?: string;
  account_name?: string;
  cost_center?: string;
  tax_treatment?: string;
  ai_reason?: string;
  ai_confidence?: number;
  classification_source?: string;
  is_inventory?: boolean;
  item_class?: string | null;
  catalog_code?: string;
  catalog_nat?: string;
  catalog_rub?: string;
  catalog_tk?: string;
  catalog_match?: boolean;
  gasto_account?: string;
  requires_bancarization?: boolean;
  destination?: string;
  project_code?: string | null;
};

type GeminiPurchaseResponse = {
  serie?: string;
  number?: string;
  issue_date?: string;
  supplier_nit?: string;
  supplier_name?: string;
  subtotal?: number | string;
  iva?: number | string;
  total?: number | string;
  total_read_from_document?: number | string;
  reconciliation_status?: string;
  reconciliation_difference?: number | string;
  cost_center?: string;
  expense_account?: string;
  items?: GeminiPurchaseItem[];
  account_lines?: Array<{
    account_code?: string;
    account_name?: string;
    cost_center?: string;
    debit?: number | string;
    credit?: number | string;
    line_type?: AccountingLineType | string;
    tax_treatment?: string;
    audit_note?: string;
  }>;
  accounts_to_upsert?: PurchaseSubmitPayload['accountsToUpsert'];
  cost_centers_to_upsert?: Array<{ code: string; name?: string; parent_code?: string }>;
  audit_metadata?: {
    document_quality?: string;
    ocr_warnings?: string[];
    tax_warnings?: string[];
    legal_warnings?: string[];
    accounting_warnings?: string[];
    reconciliation_notes?: string[];
    requires_human_review?: boolean;
    review_reason?: string;
  };
  warnings?: string[];
};

const API_BASE = '/api/v1';
const DEFAULT_COST_CENTER = 'BOG-ADM';
const ENGINE_VERSION = 'CONTA_PRO_PURCHASE_AI_RULES_CO_2026_02';
const AUTO_ROUNDING_TOLERANCE = 0.5;

const toNumber = (value: string | number | undefined | null) => {
  const parsed = Number.parseFloat(String(value ?? '0').replace(',', '.'));
  return Number.isFinite(parsed) ? parsed : 0;
};

const money = (value: number) => value.toFixed(2);

const formatMoney = (value: number) => value.toLocaleString('es-CO', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const IVA_RATES = [19, 5, 0];

const nearestIvaRate = (iva: number, base: number) => {
  if (!base) return 0;
  const rate = (iva / base) * 100;
  return IVA_RATES.reduce((best, r) => (Math.abs(r - rate) < Math.abs(best - rate) ? r : best));
};

const isValidNit = (value: string) => /^\d{6,11}(-\d)?$/.test(value.replace(/[.\s]/g, ''));

const newId = () => {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID();
  return `${Date.now()}-${Math.random()}`;
};

const normalizeDate = (value?: string) => {
  if (!value) return '';
  const clean = String(value).trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(clean)) return clean;
  const match = clean.match(/^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{4})$/);
  if (!match) return '';
  const [, dd, mm, yyyy] = match;
  return `${yyyy}-${mm.padStart(2, '0')}-${dd.padStart(2, '0')}`;
};

const normalizeAccount = (value: string) => String(value || '').replace(/\D/g, '').slice(0, 10);

const accountClassName = (accountCode: string) => {
  // Clases PUC Colombia (Decreto 2650/1993)
  const first = normalizeAccount(accountCode).charAt(0);
  if (first === '1') return 'Activo';
  if (first === '2') return 'Pasivo';
  if (first === '3') return 'Patrimonio';
  if (first === '4') return 'Ingresos';
  if (first === '5') return 'Gastos';
  if (first === '6') return 'Costos de ventas';
  if (first === '7') return 'Costos de producción';
  if (first === '8') return 'Cuentas de orden deudoras';
  if (first === '9') return 'Cuentas de orden acreedoras';
  return 'Cuenta por clasificar';
};

const accountNature = (accountCode: string): 'DEBIT' | 'CREDIT' => {
  const first = normalizeAccount(accountCode).charAt(0);
  return ['2', '3', '4', '5', '7'].includes(first) ? 'CREDIT' : 'DEBIT';
};

const normalizeCostCenter = (value?: string) => {
  const clean = String(value || DEFAULT_COST_CENTER).trim().toUpperCase().replace(/\s+/g, '-');
  return clean || DEFAULT_COST_CENTER;
};


  const isRoundingLine = (description: string, code = '') => {
    const text = `${code} ${description}`.toUpperCase();
    return /REDONDEO|ROUNDING|AJUSTE\s+MONEDA|DIFERENCIA\s+DE\s+REDONDEO|REDONDEO\s+MENOR/.test(text);
  };
const isPriorDebtLine = (description: string, code = '') => {
  const text = `${code} ${description}`.toUpperCase();
  return /DEUDA\s+ANT|DEUDA\s+ANTERIOR|SALDO\s+ANTERIOR|SALDO\s+VENCIDO|RECIBO\s+ANTERIOR|PENDIENTE\s+DE\s+PAGO|CARGO\s+ANTERIOR/.test(text);
};

const isAdvanceOrCreditLine = (description: string, code = '') => {
  const text = `${code} ${description}`.toUpperCase();
  return /PAGO\s+A\s+CUENTA|ABONO|SALDO\s+A\s+FAVOR|CREDITO\s+ANTERIOR|CRÉDITO\s+ANTERIOR|COMPENSACION|COMPENSACIÓN/.test(text);
};

const isLateFeeLine = (description: string, code = '') => {
  const text = `${code} ${description}`.toUpperCase();
  return /MORA|INTERES|INTERÉS|PENALIDAD|RECARGO|CARGO\s+POR\s+ATRASO/.test(text);
};

const normalizeLineType = (value?: string): AccountingLineType => {
  const clean = String(value || '').toUpperCase();
  if (clean === 'ROUNDING') return 'ROUNDING';
  if (clean === 'PRIOR_BALANCE') return 'PRIOR_BALANCE';
  if (clean === 'ADVANCE_PAYMENT') return 'ADVANCE_PAYMENT';
  if (clean === 'LATE_FEE') return 'LATE_FEE';
  if (clean === 'TAX') return 'TAX';
  if (clean === 'PAYABLE') return 'PAYABLE';
  if (clean === 'RETE_ICA') return 'RETE_ICA';
  if (clean === 'RETE_FUENTE') return 'RETE_FUENTE';
  if (clean === 'RETE_IVA') return 'RETE_IVA';
  return 'EXPENSE_OR_ASSET';
};

const shouldBypassReview = (item: Pick<PurchaseItem, 'description' | 'code' | 'lineSubtotal' | 'accountCode' | 'lineType'>) => {
  const amount = Math.abs(toNumber(item.lineSubtotal));
  if ((item.lineType === 'ROUNDING' || isRoundingLine(item.description, item.code)) && amount <= AUTO_ROUNDING_TOLERANCE) {
    return true;
  }
  if ((item.lineType === 'PRIOR_BALANCE' || isPriorDebtLine(item.description, item.code)) && normalizeAccount(item.accountCode)) {
    return true;
  }
  if ((item.lineType === 'ADVANCE_PAYMENT' || isAdvanceOrCreditLine(item.description, item.code)) && normalizeAccount(item.accountCode)) {
    return true;
  }
  return false;
};

const classifyPurchaseItem = (description: string, providerName = '') => {
  const text = `${description} ${providerName}`.toUpperCase();

  if (isRoundingLine(description)) {
    return { accountCode: '519595', accountName: 'Ajuste por redondeo', costCenter: DEFAULT_COST_CENTER, taxTreatment: 'Redondeo monetario del comprobante. No integra base gravable del IVA, no genera crédito fiscal y solo reconcilia el total a pagar.', aiConfidence: 0.99, aiReason: 'Línea técnica de redondeo/ajuste monetario.', requiresReview: false };
  }
  if (isPriorDebtLine(description)) {
    return { accountCode: '238005', accountName: 'Cuentas por pagar - deuda anterior', costCenter: '-', taxTreatment: 'Saldo/deuda anterior. No representa gasto nuevo ni genera nuevo IVA crédito fiscal. Validar que la obligación original fue registrada.', aiConfidence: 0.96, aiReason: 'Saldo anterior incluido en el recibo.', requiresReview: false };
  }
  if (isAdvanceOrCreditLine(description)) {
    return { accountCode: '220505', accountName: 'Compensación / pago a cuenta', costCenter: '-', taxTreatment: 'Pago a cuenta, abono o saldo a favor. No es gasto nuevo y no genera IVA.', aiConfidence: 0.96, aiReason: 'Abono, crédito o pago a cuenta.', requiresReview: false };
  }
  if (isLateFeeLine(description)) {
    return { accountCode: '519595', accountName: 'Moras, recargos e intereses por servicios', costCenter: DEFAULT_COST_CENTER, taxTreatment: 'Mora, penalidad o recargo separado del servicio principal. Deducibilidad e IVA sujetos a revisión.', aiConfidence: 0.86, aiReason: 'Mora, recargo o penalidad.', requiresReview: true };
  }
  if (/CEMENTO|ARENA|GRAVA|GRAVILLA|LADRILLO|VARILLA|ACERO|ALAMBRE(?:\s+DE\s+AMARRE)?|CONCRETO|MORTERO|BLOQUE/.test(text)) {
    return { accountCode: '1405', accountName: 'Materias primas', costCenter: 'OPS-PROD', taxTreatment: 'Material de construcción inventariable. Usar 1415 solo con vínculo explícito a obra directa; IVA descontable condicionado a soporte y destino.', aiConfidence: 0.93, aiReason: 'Material de construcción reconocido por regla local PUC.', requiresReview: false };
  }

  // Distribución obligatoria por tipo de gasto al centro de costo correcto (PUC Colombia Decreto 2650)
  if (/AGUA|ACUEDUCTO|ALCANTARILLADO|EPM|EMCALI|LUZ|ELECTRICIDAD|CODENSA|ENEL|ENERGIA|GAS|INTERNET|TELEFON|CARGO FIJO|CLARO|MOVISTAR|TIGO/.test(text)) {
    return { accountCode: '513530', accountName: 'Servicios públicos', costCenter: 'BOG-ADM', taxTreatment: 'IVA crédito fiscal si cumple causalidad, comprobante válido, fehaciencia y anotación oportuna', aiConfidence: 0.95, aiReason: 'Servicio básico identificado por proveedor/descripción.', requiresReview: false };
  }
  if (/ASESORIA|CONSULTORIA|CONSULTOR|SERVICIO PROFESIONAL|HONORARIO|AUDITORIA|LEGAL|CONTABLE/.test(text)) {
    return { accountCode: '5110', accountName: 'Honorarios', costCenter: 'BOG-ADM', taxTreatment: 'Gasto deducible sujeto a causalidad, sustento, fehaciencia y bancarización si corresponde', aiConfidence: 0.91, aiReason: 'Servicio profesional o consultoría.', requiresReview: false };
  }
  if (/FLETE|TRANSPORTE|DELIVERY|COURIER|MOVILIDAD|TRASLADO|CARGA|ENVIO/.test(text)) {
    return { accountCode: '519595', accountName: 'Otros gastos - transportes y fletes', costCenter: 'LOG-ALM', taxTreatment: 'Evaluar retención en la fuente (art. 395 E.T.) si aplica al servicio de transporte', aiConfidence: 0.9, aiReason: 'Gasto de transporte/flete.', requiresReview: false };
  }
  if (/MANTENIMIENTO|REPARACION|SOPORTE|TECNICO|SERVICIO TECNICO/.test(text)) {
    return { accountCode: '5145', accountName: 'Mantenimiento y reparaciones', costCenter: 'BOG-ADM', taxTreatment: 'Gasto deducible si está vinculado a bienes del negocio y existe sustento', aiConfidence: 0.88, aiReason: 'Mantenimiento o reparación.', requiresReview: false };
  }
  if (/UTILES|SUMINISTRO|MATERIAL|LIMPIEZA|OFICINA|PAPEL|TONER|TINTA/.test(text)) {
    return { accountCode: '519595', accountName: 'Otros gastos - suministros de operación', costCenter: 'BOG-ADM', taxTreatment: 'Gasto operativo deducible si cumple causalidad y sustento', aiConfidence: 0.87, aiReason: 'Suministros de operación/oficina.', requiresReview: false };
  }
  if (/PUBLICIDAD|MARKETING|ANUNCIO|CAMPAÑA|DISEÑO|REDES SOCIALES/.test(text)) {
    return { accountCode: '529530', accountName: 'Publicidad, propaganda y promoción', costCenter: 'BOG-COM', taxTreatment: 'Deducible si acredita necesidad comercial, contrato/orden y sustento documental', aiConfidence: 0.88, aiReason: 'Publicidad o marketing.', requiresReview: false };
  }
  if (/ALQUILER|ARRENDAMIENTO|RENTA|LOCAL|OFICINA/.test(text)) {
    return { accountCode: '5120', accountName: 'Arrendamientos', costCenter: 'BOG-ADM', taxTreatment: 'Revisar retención de arrendamientos (art. 394 E.T.), contrato y bancarización según corresponda', aiConfidence: 0.9, aiReason: 'Alquiler/arrendamiento.', requiresReview: false };
  }
  if (/LAPTOP|COMPUTADORA|IMPRESORA|MAQUINA|EQUIPO|MOBILIARIO|ACTIVO|VEHICULO/.test(text)) {
    return { accountCode: '1520', accountName: 'Equipo de oficina (activo fijo)', costCenter: 'BOG-ADM', taxTreatment: 'No enviar directo a gasto; activar y depreciar si supera política de capitalización', aiConfidence: 0.82, aiReason: 'Posible activo fijo. Requiere revisión de capitalización.', requiresReview: true };
  }
  if (/SOFTWARE|SERVIDOR|NUBE|HOSTING|SISTEMA|LICENCIA/.test(text)) {
    return { accountCode: '519595', accountName: 'Otros gastos - tecnología y sistemas', costCenter: 'TI-CORE', taxTreatment: 'Gasto TI deducible si está vinculado a la operación. Evaluar capitalización si es >1 año.', aiConfidence: 0.88, aiReason: 'Gasto de tecnología/sistemas.', requiresReview: false };
  }
  if (/PLANILLA|CAPACITACION|PERSONAL|RRHH/.test(text)) {
    return { accountCode: '5105', accountName: 'Gastos de personal', costCenter: 'RRHH', taxTreatment: 'Gasto de personal deducible si está relacionado con actividades generadoras de renta.', aiConfidence: 0.87, aiReason: 'Gasto de personal/RRHH.', requiresReview: false };
  }
  if (/MERCADERIA|PRODUCTO PARA VENTA|INVENTARIO|STOCK/.test(text)) {
    return { accountCode: '1435', accountName: 'Mercancías no fabricadas por la empresa', costCenter: 'LOG-ALM', taxTreatment: 'Afecta inventario/kardex y costo de ventas según política', aiConfidence: 0.86, aiReason: 'Mercadería/inventario.', requiresReview: false };
  }

  return { accountCode: '519595', accountName: 'Otros gastos de gestión', costCenter: DEFAULT_COST_CENTER, taxTreatment: 'Requiere revisión contable antes de postear', aiConfidence: 0.55, aiReason: 'No se identificó una regla confiable.', requiresReview: true };
};

const createItem = (costCenter = DEFAULT_COST_CENTER): PurchaseItem => ({
  id: newId(),
  code: '',
  description: '',
  unit: 'UND',
  quantity: '1.00',
  unitPrice: '0.00',
  lineSubtotal: '0.00',
  accountCode: '',
  accountName: '',
  costCenter: normalizeCostCenter(costCenter),
  taxTreatment: '',
  aiReason: '',
  aiConfidence: 0,
  requiresReview: true,
  taxable: true,
  ivaAmount: '0.00',
  totalLine: '0.00',
  lineType: 'EXPENSE_OR_ASSET',
  requiresSupport: true,
  ivaRate: 19,
  accountLocked: false,
  isInventory: false,
  itemClass: '',
  catalogCode: '',
  catalogNat: '',
  catalogRub: '',
  catalogTk: '',
  catalogMatch: false,
  gastoAccount: '',
  classificationSource: 'MANUAL',
  deductibility: '',
  ivaCredit: '',
  requiresBancarization: false,
  destination: 'DESCONOCIDO',
  projectCode: '',
});

export const PurchaseFormEnterprise = ({ form, onFormChange, tenantId, onClose, onSubmit }: PurchaseFormEnterpriseProps) => {  const [treasuryAccounts, setTreasuryAccounts] = useState<Array<{ ledger_account_code: string; bank_code: string; account_number: string }>>([]);
  useEffect(() => {
    if (!tenantId) return;
    let cancelled = false;
    getAuthToken().then(authToken => fetch(`${API_BASE}/finance/treasury/accounts`, {
      headers: { Authorization: `Bearer ${authToken}`, 'X-Tenant-Id': tenantId },
    })).then(async response => response.ok ? response.json() : [])
      .then(data => { if (!cancelled && Array.isArray(data)) setTreasuryAccounts(data); })
      .catch(() => { if (!cancelled) setTreasuryAccounts([]); });
    return () => { cancelled = true; };
  }, [tenantId]);
  const paymentAccountName = (accountCode: string) => accountCode === '110505'
    ? 'Caja general'
    : treasuryAccounts.find(account => account.ledger_account_code === accountCode)
      ? `Bancos ${treasuryAccounts.find(account => account.ledger_account_code === accountCode)?.bank_code}`
      : 'Bancos';

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [items, setItems] = useState<PurchaseItem[]>([]);
  const [supplierName, setSupplierName] = useState('');
  const [issueDate, setIssueDate] = useState(() => new Date().toLocaleDateString('en-CA', { timeZone: 'America/Bogota' }));
  const [amountsEdited, setAmountsEdited] = useState(false);
  const [accountingEdited, setAccountingEdited] = useState(false);
  const [showAccounting, setShowAccounting] = useState(false);
  const [isPosting, setIsPosting] = useState(false);
  const [isReadingAi, setIsReadingAi] = useState(false);
  const [selectedFileName, setSelectedFileName] = useState('');
  const [status, setStatusText] = useState('');
  const [statusIsError, setStatusIsError] = useState(false);
  const setStatus = (text: string, isError = false) => {
    setStatusText(text);
    setStatusIsError(isError);
  };
  const [aiWarnings, setAiWarnings] = useState<string[]>([]);
  const [explicitAccountLines, setExplicitAccountLines] = useState<ExplicitAccountLine[]>([]);
  const [aiTotalReadFromDocument, setAiTotalReadFromDocument] = useState('');
  const [aiReconciliationStatus, setAiReconciliationStatus] = useState('');
  const [aiReconciliationDifference, setAiReconciliationDifference] = useState('');
  const [aiTaxWarnings, setAiTaxWarnings] = useState<string[]>([]);
  const [aiLegalWarnings, setAiLegalWarnings] = useState<string[]>([]);
  const [aiAccountingWarnings, setAiAccountingWarnings] = useState<string[]>([]);
  const [showGuide, setShowGuide] = useState(false);
  const [modifyDetail, setModifyDetail] = useState('');

  const [guide, setGuide] = useState<GuideForm>({
    serie: 'T001',
    number: '',
    transferDate: '',
    motivoTraslado: 'COMPRA',
    modalidadTransporte: 'PUBLICO',
    pesoBrutoTotal: '0.00',
    numeroBultos: '1',
    partidaDireccion: '',
    partidaDane: '11001',
    llegadaDireccion: '',
    llegadaDane: '11001',
    transportistaNit: '',
    transportistaRazonSocial: '',
    conductorCedula: '',
    conductorLicencia: '',
    placaVehiculo: '',
  });

  const subtotalItems = useMemo(
    () => items.reduce((acc, item) => acc + toNumber(item.lineSubtotal), 0),
    [items],
  );
  // Los importes leídos del documento mandan hasta que el usuario corrige una línea.
  const documentTotal = toNumber(aiTotalReadFromDocument);
  const useDocumentAmounts = documentTotal > 0 && !amountsEdited;
  const subtotal = useDocumentAmounts ? toNumber(form.subtotal) : subtotalItems;
  const iva = useDocumentAmounts
    ? toNumber(form.iva)
    : items.reduce((acc, item) => acc + Number(money(toNumber(item.lineSubtotal) * item.ivaRate / 100)), 0);
  const total = useDocumentAmounts ? documentTotal : subtotal + iva;

  const groupedLines = useMemo(() => {
    const map = new Map<string, { accountCode: string; accountName: string; costCenter: string; amount: number; taxTreatment: string }>();
    items.forEach((item) => {
      if (!item.accountCode) return;
      const costCenter = normalizeCostCenter(item.costCenter || form.costCenter);
      const key = `${normalizeAccount(item.accountCode)}|${costCenter}`;
      const lineIva = item.taxable
        ? toNumber(item.ivaAmount) || Number(money(toNumber(item.lineSubtotal) * item.ivaRate / 100))
        : 0;
      const costIva = item.ivaCredit === 'SI' ? 0 : lineIva;
      const current = map.get(key);
      if (current) current.amount += toNumber(item.lineSubtotal) + costIva;
      else map.set(key, {
        accountCode: normalizeAccount(item.accountCode),
        accountName: item.accountName,
        costCenter,
        amount: toNumber(item.lineSubtotal) + costIva,
        taxTreatment: item.taxTreatment,
      });
    });
    return Array.from(map.values());
  }, [items, form.costCenter]);

  const accountingLines = useMemo<ExplicitAccountLine[]>(() => {
    if (explicitAccountLines.length > 0 && !amountsEdited && !accountingEdited) {
      return explicitAccountLines;
    }

    // Al corregir la factura se recalcula el asiento; las retenciones leídas se conservan.
    const retentions = explicitAccountLines.filter((line) => line.lineType.startsWith('RETE_'));
    const retained = retentions.reduce((acc, line) => acc + toNumber(line.credit), 0);
    const deductibleIva = items.reduce((acc, item) => {
      if (item.ivaCredit !== 'SI' || !item.taxable) return acc;
      return acc + (toNumber(item.ivaAmount) || Number(money(toNumber(item.lineSubtotal) * item.ivaRate / 100)));
    }, 0);

    return [
      ...groupedLines.map((line) => ({
        accountCode: line.accountCode,
        accountName: line.accountName,
        costCenter: normalizeCostCenter(line.costCenter),
        debit: money(line.amount),
        credit: '0.00',
        lineType: 'EXPENSE_OR_ASSET' as AccountingLineType,
        taxTreatment: line.taxTreatment,
      })),
      {
        accountCode: '240805',
        accountName: 'IVA crédito fiscal',
        costCenter: '-',
        debit: money(deductibleIva),
        credit: '0.00',
        lineType: 'TAX' as AccountingLineType,
        taxTreatment: 'Crédito fiscal condicionado a comprobante válido, causalidad, fehaciencia y anotación oportuna',
      },
      ...retentions,
      {
        accountCode: '220505',
        accountName: 'Cuentas por pagar comerciales',
        costCenter: '-',
        debit: '0.00',
        credit: money(total - retained),
        lineType: 'PAYABLE' as AccountingLineType,
        taxTreatment: 'Obligación comercial por comprobante de compra',
      },
    ].filter((line) => toNumber(line.debit) !== 0 || toNumber(line.credit) !== 0);
  }, [explicitAccountLines, amountsEdited, accountingEdited, groupedLines, iva, total]);

  const accountsToUpsert = useMemo(() => {
    const map = new Map<string, PurchaseSubmitPayload['accountsToUpsert'][number]>();
    accountingLines.forEach((line) => {
      if (!line.accountCode) return;
      map.set(line.accountCode, {
        accountCode: line.accountCode,
        accountName: line.accountName || 'Cuenta por clasificar',
        accountClass: accountClassName(line.accountCode),
        nature: accountNature(line.accountCode),
        taxTreatment: line.taxTreatment,
        requiresReview: line.accountCode === '519595' && line.lineType !== 'ROUNDING',
      });
    });
    map.set('240805', {
      accountCode: '240805',
      accountName: 'IVA crédito fiscal',
      accountClass: accountClassName('240805'),
      nature: 'DEBIT',
      taxTreatment: 'Crédito fiscal condicionado a comprobante válido, fehaciencia, causalidad y anotación oportuna',
      requiresReview: false,
    });
    map.set('220505', {
      accountCode: '220505',
      accountName: 'Cuentas por pagar comerciales',
      accountClass: accountClassName('220505'),
      nature: 'CREDIT',
      taxTreatment: 'Obligación comercial por comprobante pendiente de pago',
      requiresReview: false,
    });
    return Array.from(map.values());
  }, [accountingLines]);

  const costCentersToUpsert = useMemo(() => {
    const codes = new Set<string>();
    items.forEach((item) => {
      const cc = normalizeCostCenter(item.costCenter || form.costCenter);
      if (cc !== '-') codes.add(cc);
    });
    accountingLines.forEach((line) => {
      const cc = normalizeCostCenter(line.costCenter || form.costCenter);
      if (line.costCenter !== '-' && cc !== '-') codes.add(cc);
    });
    if (codes.size === 0) codes.add(normalizeCostCenter(form.costCenter));
    return Array.from(codes).map((code) => ({ code, name: code, source: 'PURCHASE_FORM' as const }));
  }, [items, form.costCenter, accountingLines]);

  const updateField = (key: keyof PurchaseFormData, value: string) => {
    const next = { ...form, [key]: value };

    if (key === 'costCenter') {
      setAccountingEdited(true);
      const previousGeneralCostCenter = normalizeCostCenter(form.costCenter);
      const nextCostCenter = normalizeCostCenter(value);

      setItems((prev) =>
        prev.map((item) => {
          const itemCostCenter = normalizeCostCenter(item.costCenter);
          const shouldUpdate =
            !item.costCenter ||
            itemCostCenter === DEFAULT_COST_CENTER ||
            itemCostCenter === previousGeneralCostCenter;

          return shouldUpdate ? { ...item, costCenter: nextCostCenter } : item;
        }),
      );
    }

    onFormChange(next);
  };

  const updateItem = (id: string, key: keyof PurchaseItem, value: string) => {
    if (['quantity', 'unitPrice', 'lineSubtotal', 'ivaRate'].includes(key)) setAmountsEdited(true);
    if (['accountCode', 'accountName', 'costCenter'].includes(key)) setAccountingEdited(true);
    setItems((prev) =>
      prev.map((item) => {
        if (item.id !== id) return item;
        const next = { ...item, [key]: value } as PurchaseItem;
        if (key === 'ivaRate') next.ivaRate = toNumber(value);
        if (['accountCode', 'accountName', 'costCenter'].includes(key)) next.accountLocked = true;

        if (key === 'quantity' || key === 'unitPrice') {
          next.lineSubtotal = money(toNumber(next.quantity) * toNumber(next.unitPrice));
        }

        if (key === 'accountCode') {
          next.accountCode = normalizeAccount(value);
        }

        if (key === 'costCenter') {
          next.costCenter = normalizeCostCenter(value);
        }

        if (key === 'description' && !item.accountLocked) {
          const c = classifyPurchaseItem(value, supplierName);
          next.accountCode = c.accountCode;
          next.accountName = c.accountName;
          next.taxTreatment = c.taxTreatment;
          next.aiReason = c.aiReason;
          next.aiConfidence = c.aiConfidence;
          next.requiresReview = c.requiresReview;
          next.lineType = isRoundingLine(value)
            ? 'ROUNDING'
            : isPriorDebtLine(value)
              ? 'PRIOR_BALANCE'
              : isAdvanceOrCreditLine(value)
                ? 'ADVANCE_PAYMENT'
                : isLateFeeLine(value)
                  ? 'LATE_FEE'
                  : 'EXPENSE_OR_ASSET';
          next.taxable = next.lineType === 'EXPENSE_OR_ASSET';
          next.requiresSupport = c.requiresReview;
          next.ivaRate = next.taxable ? item.ivaRate || 19 : 0;
          // Distribuir al centro de costo correcto según el tipo de gasto (OBLIGATORIO)
          next.costCenter = next.lineType === 'PRIOR_BALANCE' || next.lineType === 'ADVANCE_PAYMENT'
            ? '-'
            : normalizeCostCenter(c.costCenter || form.costCenter || next.costCenter || DEFAULT_COST_CENTER);
        }

        return next;
      }),
    );
  };

  const addItem = () => setItems((prev) => [...prev, createItem(form.costCenter)]);
  const removeItem = (id: string) => {
    setAmountsEdited(true);
    setItems((prev) => prev.filter((item) => item.id !== id));
  };

  const applyGeminiPayload = (payload: GeminiPurchaseResponse) => {
    const nextSerie = payload.serie || form.serie || '';
    const nextNumber = payload.number || form.number || '';
    const nextSupplierRuc = payload.supplier_nit || form.supplierNit || '';
    const nextSupplierName = payload.supplier_name || supplierName || '';
    const nextCostCenter = normalizeCostCenter(payload.cost_center || form.costCenter || DEFAULT_COST_CENTER);

    const documentRate = nearestIvaRate(toNumber(payload.iva), toNumber(payload.subtotal));

    const mappedItems = (payload.items || []).map((raw) => {
      const description = String(raw.description || '');
      const fallback = classifyPurchaseItem(description, nextSupplierName);
      const qty = toNumber(raw.quantity || 1);
      const unitPrice = toNumber(raw.unit_price || 0);
      const lineSubtotal = toNumber(raw.line_subtotal || qty * unitPrice);
      const accountCode = normalizeAccount(String(raw.account_code || fallback.accountCode));
      const aiConfidence = Number(raw.ai_confidence ?? fallback.aiConfidence);

      const lineType = normalizeLineType(String(raw.line_type || ''));
      const detectedLineType = lineType !== 'EXPENSE_OR_ASSET'
        ? lineType
        : isRoundingLine(description, String(raw.code || ''))
          ? 'ROUNDING'
          : isPriorDebtLine(description, String(raw.code || ''))
            ? 'PRIOR_BALANCE'
            : isAdvanceOrCreditLine(description, String(raw.code || ''))
              ? 'ADVANCE_PAYMENT'
              : isLateFeeLine(description, String(raw.code || ''))
                ? 'LATE_FEE'
                : 'EXPENSE_OR_ASSET';

      const requiresSupport = Boolean(raw.requires_support ?? fallback.requiresReview);
      const requiresReview = shouldBypassReview({
        description,
        code: String(raw.code || ''),
        lineSubtotal: money(lineSubtotal),
        accountCode,
        lineType: detectedLineType as AccountingLineType,
      })
        ? false
        : Boolean(requiresSupport || aiConfidence < 0.8 || (accountCode === '519595' && detectedLineType !== 'ROUNDING'));

      return {
        id: newId(),
        code: String(raw.code || ''),
        description,
        unit: String(raw.unit || 'UND'),
        quantity: money(qty),
        unitPrice: money(unitPrice),
        lineSubtotal: money(lineSubtotal),
        accountCode,
        accountName: String(raw.account_name || fallback.accountName),
        costCenter: detectedLineType === 'PRIOR_BALANCE' || detectedLineType === 'ADVANCE_PAYMENT'
          ? '-'
          : normalizeCostCenter(raw.cost_center || nextCostCenter),
        taxTreatment: String(raw.tax_treatment || fallback.taxTreatment),
        aiReason: String(raw.ai_reason || fallback.aiReason),
        aiConfidence,
        requiresReview,
        taxable: Boolean(raw.taxable ?? detectedLineType === 'EXPENSE_OR_ASSET'),
        ivaAmount: money(toNumber(raw.iva_amount || 0)),
        totalLine: money(toNumber(raw.total_line || lineSubtotal)),
        lineType: detectedLineType as AccountingLineType,
        requiresSupport,
        ivaRate: toNumber(raw.iva_amount) > 0
          ? nearestIvaRate(toNumber(raw.iva_amount), lineSubtotal)
          : (raw.taxable ?? detectedLineType === 'EXPENSE_OR_ASSET') ? documentRate : 0,
        accountLocked: true,
        isInventory: Boolean(raw.is_inventory),
        itemClass: String(raw.item_class || ''),
        catalogCode: String(raw.catalog_code || ''),
        catalogNat: String(raw.catalog_nat || ''),
        catalogRub: String(raw.catalog_rub || ''),
        catalogTk: String(raw.catalog_tk || ''),
        catalogMatch: Boolean(raw.catalog_match),
        gastoAccount: String(raw.gasto_account || ''),
        classificationSource: String(raw.classification_source || 'AI'),
        deductibility: String(raw.deductibility || ''),
        ivaCredit: String(raw.iva_credit || ''),
        requiresBancarization: Boolean(raw.requires_bancarization),
        destination: String(raw.destination || 'DESCONOCIDO'),
        projectCode: String(raw.project_code || ''),
      };
    });

    const mappedAccountLines: ExplicitAccountLine[] = (payload.account_lines || []).map((raw) => ({
      accountCode: normalizeAccount(String(raw.account_code || '')),
      accountName: String(raw.account_name || 'Cuenta por clasificar'),
      costCenter: String(raw.cost_center || '-').toUpperCase(),
      debit: money(toNumber(raw.debit || 0)),
      credit: money(toNumber(raw.credit || 0)),
      lineType: normalizeLineType(String(raw.line_type || 'EXPENSE_OR_ASSET')),
      taxTreatment: String(raw.tax_treatment || ''),
      auditNote: String(raw.audit_note || ''),
    })).filter((line) => line.accountCode && (toNumber(line.debit) !== 0 || toNumber(line.credit) !== 0));

    const mergedWarnings = [
      ...(payload.warnings || []),
      ...(payload.audit_metadata?.ocr_warnings || []),
      ...(payload.audit_metadata?.reconciliation_notes || []),
    ];

    setIssueDate(normalizeDate(payload.issue_date));
    setSupplierName(nextSupplierName);
    setItems(mappedItems);
    setExplicitAccountLines(mappedAccountLines);
    setAiTotalReadFromDocument(money(toNumber(payload.total_read_from_document || payload.total || 0)));
    setAiReconciliationStatus(String(payload.reconciliation_status || ''));
    setAiReconciliationDifference(money(toNumber(payload.reconciliation_difference || 0)));
    setAiTaxWarnings(payload.audit_metadata?.tax_warnings || []);
    setAiLegalWarnings(payload.audit_metadata?.legal_warnings || []);
    setAiAccountingWarnings(payload.audit_metadata?.accounting_warnings || []);
    setAiWarnings(mergedWarnings);

    onFormChange({
      ...form,
      serie: nextSerie,
      number: nextNumber,
      supplierNit: nextSupplierRuc,
      subtotal: money(toNumber(payload.subtotal ?? mappedItems.reduce((a, i) => a + toNumber(i.lineSubtotal), 0))),
      iva: money(toNumber(payload.iva ?? mappedItems.reduce((a, i) => a + toNumber(i.ivaAmount), 0))),
      expenseAccount: normalizeAccount(String(payload.expense_account || mappedItems[0]?.accountCode || form.expenseAccount || '519595')),
      costCenter: nextCostCenter,
    });

    setAmountsEdited(false);
    setAccountingEdited(false);
    setStatus('Factura leída. Revisa los datos antes de guardar.');
  };

  const readInvoiceWithGemini = async (file: File) => {
    setIsReadingAi(true);
    setSelectedFileName(file.name);
    setStatus('');
    setAiWarnings([]);

    try {
      const currentTenantId = tenantId || localStorage.getItem('tenant_id') || '11111111-1111-1111-1111-111111111111'

      const token = await getAuthToken();
      if (!token) throw new Error('Inicia sesión para procesar documentos.');
      const formData = new FormData();
      formData.append('file', file);

      const response = await fetch(`${API_BASE}/purchases/process-ia`, {
        method: 'POST',
        headers: {
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          'X-Tenant-Id': currentTenantId,
        },
        body: formData,
      });

      if (!response.ok) {
        throw new Error(await response.text());
      }

      const payload = (await response.json()) as GeminiPurchaseResponse;
      applyGeminiPayload(payload);
    } catch (error) {
      setStatus(`No se pudo leer la factura. ${error instanceof Error ? error.message : 'Error desconocido'}`, true);
    } finally {
      setIsReadingAi(false);
    }
  };

  const openGuideFromInvoice = () => {
    setGuide((prev) => ({
      ...prev,
      transferDate: issueDate || prev.transferDate,
      motivoTraslado: 'COMPRA',
      numeroBultos: String(Math.max(items.length, 1)),
    }));
    setShowGuide(true);
  };

  const validateBeforeSubmit = () => {
    if (!form.serie.trim()) return 'Falta serie.';
    if (!form.number.trim()) return 'Falta número.';
    if (!issueDate.trim()) return 'Falta fecha.';
    if (!isValidNit(form.supplierNit)) return 'NIT proveedor inválido.';
    if (!supplierName.trim()) return 'Falta razón social proveedor.';
    if (items.length === 0) return 'Agrega al menos un item.';
    if (total <= 0) return 'Total inválido.';
    const totalDebit = accountingLines.reduce((acc, line) => acc + toNumber(line.debit), 0);
    const totalCredit = accountingLines.reduce((acc, line) => acc + toNumber(line.credit), 0);
    if (Math.abs(totalDebit - totalCredit) > 0.01) return `Asiento descuadrado: Debe ${money(totalDebit)} != Haber ${money(totalCredit)}.`;

    for (const item of items) {
      if (!item.description.trim()) return 'Hay un item sin descripción.';
      if (!normalizeAccount(item.accountCode)) return `Item ${item.description}: falta cuenta contable.`;
      if (item.costCenter !== '-' && !normalizeCostCenter(item.costCenter)) return `Item ${item.description}: falta centro de costo.`;

      if (shouldBypassReview(item)) {
        continue;
      }

      if (item.requiresReview && !modifyDetail.trim()) {
        return `Item ${item.description}: requiere revisión contable. Escribe el sustento.`;
      }
    }
    return '';
  };

  const clearFormLabels = () => {
    setItems([]);
    setSupplierName('');
    setIssueDate(new Date().toLocaleDateString('en-CA', { timeZone: 'America/Bogota' }));
    setStatus('');
    setAmountsEdited(false);
    setAccountingEdited(false);
    setModifyDetail('');
    setAiWarnings([]);
    setSelectedFileName('');
    setExplicitAccountLines([]);
    setAiTotalReadFromDocument('');
    setAiReconciliationStatus('');
    setAiReconciliationDifference('');
    setAiTaxWarnings([]);
    setAiLegalWarnings([]);
    setAiAccountingWarnings([]);
    if (fileInputRef.current) fileInputRef.current.value = '';
    onFormChange({ ...form, serie: '', number: '', supplierNit: '', subtotal: '0.00', iva: '0.00', expenseAccount: '', costCenter: DEFAULT_COST_CENTER });
  };

  const handleSubmit = async () => {
    const error = validateBeforeSubmit();
    if (error) {
      setStatus(error, true);
      if (/cuenta|Asiento|centro de costo/.test(error)) setShowAccounting(true);
      return;
    }

    const firstLine = groupedLines[0];
    const nextForm: PurchaseFormData = {
      ...form,
      subtotal: money(subtotal),
      iva: money(iva),
      expenseAccount: firstLine?.accountCode || normalizeAccount(form.expenseAccount) || '519595',
      costCenter: firstLine?.costCenter || normalizeCostCenter(form.costCenter),
    };

    const normalizedItems = items.map((item) => ({
      code: item.code,
      description: item.description,
      unit: item.unit,
      quantity: item.quantity,
      unitPrice: item.unitPrice,
      lineSubtotal: item.lineSubtotal,
      accountCode: normalizeAccount(item.accountCode),
      accountName: item.accountName,
      costCenter: normalizeCostCenter(item.costCenter || nextForm.costCenter),
      taxTreatment: item.taxTreatment,
      aiReason: item.aiReason,
      aiConfidence: item.aiConfidence,
      requiresReview: item.requiresReview,
      taxable: item.taxable,
      ivaAmount: money(toNumber(item.lineSubtotal) * item.ivaRate / 100),
      totalLine: money(toNumber(item.lineSubtotal) * (1 + item.ivaRate / 100)),
      lineType: item.lineType,
      requiresSupport: item.requiresSupport,
      isInventory: item.isInventory,
      itemClass: item.itemClass,
      catalogCode: item.catalogCode,
      catalogNat: item.catalogNat,
      catalogRub: item.catalogRub,
      catalogTk: item.catalogTk,
      catalogMatch: item.catalogMatch,
      gastoAccount: item.gastoAccount,
      classificationSource: item.classificationSource,
      deductibility: item.deductibility,
      ivaCredit: item.ivaCredit,
      requiresBancarization: item.requiresBancarization,
      destination: item.destination,
      projectCode: item.projectCode,
    }));

    const submitPayload: PurchaseSubmitPayload = {
      form: nextForm,
      supplierName,
      issueDate,
      paymentType: form.paymentType ?? 'CONTADO',
      subtotal: money(subtotal),
      iva: money(iva),
      total: money(total),
      items: normalizedItems,
      accountLines: accountingLines.map((line) => {
        const isPaidPayable = paymentType === 'CONTADO' && line.lineType === 'PAYABLE';
        const paymentAccount = form.paymentAccount || '110505';
        return {
        accountCode: isPaidPayable ? paymentAccount : line.accountCode,
        accountName: isPaidPayable ? paymentAccountName(paymentAccount) : line.accountName,
        costCenter: line.costCenter,
        debit: line.debit,
        credit: line.credit,
        lineType: line.lineType,
        taxTreatment: line.taxTreatment,
        auditNote: line.auditNote,
      }; }),
      accountsToUpsert,
      costCentersToUpsert,
      auditMetadata: {
        source: selectedFileName ? 'GEMINI' : 'MANUAL',
        selectedFileName,
        aiWarnings,
        modifyReason: '',
        modifyDetail,
        engineVersion: ENGINE_VERSION,
        totalReadFromDocument: aiTotalReadFromDocument || money(total),
        reconciliationStatus: aiReconciliationStatus,
        reconciliationDifference: aiReconciliationDifference,
        accountingWarnings: aiAccountingWarnings,
        taxWarnings: aiTaxWarnings,
        legalWarnings: aiLegalWarnings,
      },
    };

    onFormChange(nextForm);
    setIsPosting(true);

      try {
    await onSubmit(submitPayload);

    clearFormLabels();
    onClose();
  } catch (error) {
    setStatus(
      `No se pudo guardar la compra. ${
        error instanceof Error ? error.message : 'Error desconocido'
      }`,
      true,
    );
  } finally {
    setIsPosting(false);
  }
  };

  const warnings = Array.from(new Set([...aiWarnings, ...aiTaxWarnings, ...aiLegalWarnings, ...aiAccountingWarnings]));
  const itemsToSupport = items.filter((item) => item.requiresReview && !shouldBypassReview(item));
  const paymentType = form.paymentType ?? 'CONTADO';

  return (
    <div className="sheet-form pro-form invoice-form">
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*,.pdf,application/pdf"
        style={{ display: 'none' }}
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) void readInvoiceWithGemini(file);
          event.target.value = '';
        }}
      />
      <div className="invoice-toolbar">
        <Button appearance="secondary" onClick={() => fileInputRef.current?.click()} disabled={isReadingAi}>
          {isReadingAi ? 'Leyendo factura...' : 'Leer factura (imagen/PDF)'}
        </Button>
        <span>{selectedFileName}</span>
      </div>

      <div className="invoice-head">
        <div>
          <Field label="Proveedor"><Input value={supplierName} onChange={(_, d) => setSupplierName(d.value)} /></Field>
          <Field label="NIT"><Input value={form.supplierNit} onChange={(_, d) => updateField('supplierNit', d.value)} /></Field>
        </div>
        <div>
          <div className="invoice-number">
            <Field label="Serie"><Input value={form.serie} onChange={(_, d) => updateField('serie', d.value)} /></Field>
            <Field label="Número"><Input value={form.number} onChange={(_, d) => updateField('number', d.value)} /></Field>
          </div>
          <Field label="Fecha"><Input type="date" value={issueDate} onChange={(_, d) => setIssueDate(d.value)} /></Field>
          <Field label="Forma de pago">
            <select value={paymentType} onChange={(e) => updateField('paymentType', e.target.value)}>
              <option value="CONTADO">Contado</option>
              <option value="CREDITO">Crédito</option>
            </select>
          </Field>
          {paymentType === 'CONTADO' && (
            <Field label="Pagado mediante">
              <select value={form.paymentAccount || '110505'} onChange={(e) => updateField('paymentAccount', e.target.value)}>
                <option value="110505">Caja general · 110505</option>
                {treasuryAccounts.map(account => <option key={`${account.ledger_account_code}-${account.account_number}`} value={account.ledger_account_code}>Banco {account.bank_code} ····{account.account_number.slice(-4)} · {account.ledger_account_code}</option>)}
              </select>
            </Field>
          )}
          {paymentType === 'CREDITO' && (
            <Field label="Vencimiento">
              <Input type="date" value={(form as any).dueDate ?? ''} onChange={(_, d) => updateField('dueDate' as any, d.value)} />
            </Field>
          )}
        </div>
      </div>

      <table className="erp-table pro-input-table invoice-lines">
        <thead>
          <tr>
            <th>Descripción</th><th className="w-unit">Unidad</th><th className="w-qty">Cant.</th><th className="w-money">Precio</th><th className="w-rate">IVA</th><th className="w-money">Valor</th><th className="w-del" />
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id}>
              <td><input aria-label="Descripción" value={item.description} onChange={(e) => updateItem(item.id, 'description', e.target.value)} /></td>
              <td><input aria-label="Unidad" value={item.unit} onChange={(e) => updateItem(item.id, 'unit', e.target.value)} /></td>
              <td><input aria-label="Cantidad" inputMode="decimal" className="num" value={item.quantity} onChange={(e) => updateItem(item.id, 'quantity', e.target.value)} /></td>
              <td><input aria-label="Precio unitario" inputMode="decimal" className="num" value={item.unitPrice} onChange={(e) => updateItem(item.id, 'unitPrice', e.target.value)} /></td>
              <td>
                <select aria-label="IVA" value={item.ivaRate} onChange={(e) => updateItem(item.id, 'ivaRate', e.target.value)}>
                  {IVA_RATES.map((rate) => <option key={rate} value={rate}>{rate}%</option>)}
                </select>
              </td>
              <td><input aria-label="Valor" inputMode="decimal" className="num" value={item.lineSubtotal} onChange={(e) => updateItem(item.id, 'lineSubtotal', e.target.value)} /></td>
              <td><button type="button" className="icon-btn" aria-label="Quitar línea" onClick={() => removeItem(item.id)}>×</button></td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="invoice-foot">
        <div>
          <Button appearance="secondary" onClick={addItem}>+ Agregar línea</Button>
        </div>
        <dl className="invoice-totals">
          <dt>Subtotal</dt><dd>$ {formatMoney(subtotal)}</dd>
          <dt>IVA</dt><dd>$ {formatMoney(iva)}</dd>
          <dt className="grand">Total</dt><dd className="grand">$ {formatMoney(total)}</dd>
          {documentTotal > 0 && Math.abs(documentTotal - total) > 1 && (
            <><dt className="note">El documento dice</dt><dd className="note">$ {formatMoney(documentTotal)}</dd></>
          )}
        </dl>
      </div>

      {warnings.length > 0 && (
        <details className="invoice-details">
          <summary>Avisos de la lectura ({warnings.length})</summary>
          <ul>{warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
        </details>
      )}

      <details className="invoice-details" open={showAccounting} onToggle={(e) => setShowAccounting(e.currentTarget.open)}>
        <summary>Contabilidad</summary>
        {items.length > 0 && (
          <div className="pro-table-wrap">
            <table className="erp-table pro-input-table invoice-accounts">
              <thead><tr><th>Línea</th><th>Código</th><th>Cuenta PUC</th><th>Nombre cuenta</th><th>Centro costo</th><th>Criterio tributario</th><th>IA / almacén</th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td title={item.aiReason}>{item.description}</td>
                    <td><input aria-label="Código" value={item.code} onChange={(e) => updateItem(item.id, 'code', e.target.value)} /></td>
                    <td><input aria-label="Cuenta" value={item.accountCode} onChange={(e) => updateItem(item.id, 'accountCode', e.target.value)} /></td>
                    <td><input aria-label="Nombre cuenta" value={item.accountName} onChange={(e) => updateItem(item.id, 'accountName', e.target.value)} /></td>
                    <td><input aria-label="Centro costo" value={item.costCenter} onChange={(e) => updateItem(item.id, 'costCenter', e.target.value)} /></td>
                    <td><input aria-label="Criterio tributario" value={item.taxTreatment} title={item.taxTreatment} onChange={(e) => updateItem(item.id, 'taxTreatment', e.target.value)} /></td>
                    <td title={item.aiReason}>{Math.round(item.aiConfidence * 100)}%{item.isInventory ? ` · ${item.catalogCode || 'inventario'}` : ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="pro-form-grid two">
          <Field label="Cuenta por defecto"><Input value={form.expenseAccount} onChange={(_, d) => updateField('expenseAccount', d.value)} /></Field>
          <Field label="Centro de costo general"><Input value={form.costCenter} onChange={(_, d) => updateField('costCenter', d.value)} /></Field>
        </div>
        <table className="erp-table pro-ledger-table">
          <thead><tr><th>Cuenta</th><th>Descripción</th><th>Centro costo</th><th>Debe</th><th>Haber</th></tr></thead>
          <tbody>
            {accountingLines.map((line, index) => (
              <tr key={`${line.accountCode}-${line.costCenter}-${index}`}>
                <td>{paymentType === 'CONTADO' && line.lineType === 'PAYABLE' ? (form.paymentAccount || '110505') : line.accountCode}</td>
                <td>{paymentType === 'CONTADO' && line.lineType === 'PAYABLE' ? paymentAccountName(form.paymentAccount || '110505') : line.accountName}</td>
                <td>{line.costCenter}</td>
                <td style={{ textAlign: 'right' }}>{line.debit}</td>
                <td style={{ textAlign: 'right' }}>{line.credit}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>

      {itemsToSupport.length > 0 && (
        <Field label={`Sustento contable (${itemsToSupport.map((item) => item.description || 'línea sin descripción').join(', ')})`}>
          <Input value={modifyDetail} onChange={(_, d) => setModifyDetail(d.value)} />
        </Field>
      )}

      {showGuide && (
        <section className="dashboard-card" style={{ padding: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Text weight="semibold">Guía de remisión</Text>
            <Button appearance="secondary" onClick={() => setShowGuide(false)}>Cerrar guía</Button>
          </div>
          <div className="pro-form-grid three" style={{ marginTop: 12 }}>
            {Object.entries(guide).map(([key, value]) => (
              <Field key={key} label={key}><Input value={value} onChange={(_, d) => setGuide((prev) => ({ ...prev, [key]: d.value }))} /></Field>
            ))}
          </div>
          <div className="pro-table-wrap" style={{ marginTop: 10 }}>
            <table className="erp-table pro-ledger-table">
              <thead><tr><th>Producto</th><th>Unidad</th><th>Cantidad</th><th>Código de almacén</th></tr></thead>
              <tbody>{items.map((item) => (
                <tr key={`guide-${item.id}`}>
                  <td>{item.description}</td><td>{item.unit}</td><td>{item.quantity}</td>
                  <td>{item.catalogCode || item.code || 'Se asignará en almacén'}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        </section>
      )}

      {status && <MessageBar layout="multiline" intent={statusIsError ? 'error' : 'success'}><MessageBarBody>{status}</MessageBarBody></MessageBar>}

      <div className="sheet-footer pro-action-bar">
        <Button appearance="secondary" onClick={openGuideFromInvoice}>Generar guía</Button>
        <Button appearance="secondary" onClick={onClose}>Cancelar</Button>
        <button type="button" className="btn-fluent-primary" onClick={handleSubmit} disabled={isPosting}>{isPosting ? 'Guardando...' : 'Guardar factura'}</button>
      </div>
    </div>
  );
};

export default PurchaseFormEnterprise;
