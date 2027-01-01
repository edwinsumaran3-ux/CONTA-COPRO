/* CONTA_PRO: convertido desde PurchaseFormEnterprise.tsx para ventas.
   Asiento base: Debe 130505 CxC, Haber 41xx ingresos (PUC), Haber 240805 IVA debito fiscal.
*/
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Button, Field, Input, MessageBar, MessageBarBody, Text } from '@fluentui/react-components';
import { Search24Regular } from '@fluentui/react-icons';
import { getAuthToken } from '../../utils/authToken';

export type SaleFormData = {
  serie: string;
  number: string;
  customerNit: string;
  subtotal: string;
  iva: string;
  revenueAccount: string;
  costCenter: string;
};

type SaleItem = {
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
  lineType: SaleLineType;
  requiresSupport: boolean;
  warehouseId: string;
  taxRate: string;
  taxCategory: 'GRAVADO' | 'EXENTO' | 'EXCLUIDO' | 'NO_SUJETO';
  inventoryTracked: boolean;
};

type SaleProduct = { id: string; sku: string; name: string; unit_of_measure: string; default_sales_account?: string | null; item_class: string };
type SaleWarehouse = { id: string; code: string; name: string };
type SaleStockBalance = { product_id: string; warehouse_id: string; balance_qty: number };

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

type RucValidationState = 'idle' | 'validating' | 'valid' | 'invalid' | 'unknown';

type SaleLineType =
  | 'REVENUE'
  | 'TAX'
  | 'RECEIVABLE'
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
  lineType: SaleLineType;
  taxTreatment: string;
  auditNote?: string;
};

export type SaleSubmitPayload = {
  form: SaleFormData;
  customerName: string;
  issueDate: string;
  subtotal: string;
  iva: string;
  total: string;
  paymentMethod: 'CREDIT' | 'CASH' | 'BANK' | 'TRANSFER';
  paymentAccountCode: string;
  retentions: { reteFuente: string; reteIva: string; reteIca: string };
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
    lineType: SaleLineType;
    requiresSupport: boolean;
    warehouseId: string;
    taxRate: string;
    taxCategory: 'GRAVADO' | 'EXENTO' | 'EXCLUIDO' | 'NO_SUJETO';
    inventoryTracked: boolean;
  }>;
  accountLines: Array<{
    accountCode: string;
    accountName: string;
    costCenter: string;
    debit: string;
    credit: string;
    lineType: SaleLineType;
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
    source: 'SALE_FORM' | 'GEMINI' | 'MANUAL';
  }>;
  guideRemission?: {
    enabled: boolean;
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
    sourceDocument: {
      serie: string;
      number: string;
      issueDate: string;
      customerNit: string;
      customerName: string;
    };
    items: Array<{
      code: string;
      description: string;
      unit: string;
      quantity: string;
    }>;
  };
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

type SaleFormEnterpriseProps = {
  form: SaleFormData;
  onFormChange: (next: SaleFormData) => void;
  tenantId?: string;
  onClose: () => void;
  onSubmit: (payload: SaleSubmitPayload) => Promise<void> | void;
};

type GeminiSaleItem = {
  code?: string;
  product_code?: string;
  sku?: string;
  description?: string;
  product_description?: string;
  name?: string;
  unit?: string;
  quantity?: number | string;
  qty?: number | string;
  unit_price?: number | string;
  unitPrice?: number | string;
  price?: number | string;
  line_subtotal?: number | string;
  lineSubtotal?: number | string;
  subtotal?: number | string;
  taxable?: boolean;
  iva_amount?: number | string;
  ivaAmount?: number | string;
  total_line?: number | string;
  totalLine?: number | string;
  line_type?: SaleLineType | string;
  lineType?: SaleLineType | string;
  deductibility?: string;
  iva_credit?: string;
  requires_support?: boolean;
  requires_review?: boolean;
  requiresReview?: boolean;
  account_code?: string;
  accountCode?: string;
  account_name?: string;
  accountName?: string;
  cost_center?: string;
  costCenter?: string;
  tax_treatment?: string;
  taxTreatment?: string;
  ai_reason?: string;
  ai_confidence?: number;
};

type GeminiSaleResponse = {
  serie?: string;
  number?: string;
  issue_date?: string;
  customer_nit?: string;
  customer_name?: string;
  subtotal?: number | string;
  iva?: number | string;
  total?: number | string;
  total_read_from_document?: number | string;
  reconciliation_status?: string;
  reconciliation_difference?: number | string;
  cost_center?: string;
  revenue_account?: string;
  items?: GeminiSaleItem[];
  line_items?: GeminiSaleItem[];
  account_lines?: Array<{
    account_code?: string;
    account_name?: string;
    cost_center?: string;
    debit?: number | string;
    credit?: number | string;
    line_type?: SaleLineType | string;
    tax_treatment?: string;
    audit_note?: string;
  }>;
  accounts_to_upsert?: SaleSubmitPayload['accountsToUpsert'];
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
const ENGINE_VERSION = 'CONTA_PRO_SALE_AI_RULES_CO_2026_01';
const AUTO_ROUNDING_TOLERANCE = 0.5;

const RECEIVABLE_ACCOUNT = '130505';
const RECEIVABLE_NAME = 'Cuentas por cobrar comerciales';
const SALES_IGV_ACCOUNT = '240805';
const SALES_IGV_NAME = 'IVA débito fiscal';
const DEFAULT_SERVICE_REVENUE_ACCOUNT = '4135';
const DEFAULT_GOODS_REVENUE_ACCOUNT = '4135';
const ROUNDING_INCOME_ACCOUNT = '429595';
const ROUNDING_EXPENSE_ACCOUNT = '519595';

const toNumber = (value: string | number | undefined | null) => {
  const parsed = Number.parseFloat(String(value ?? '0').replace(',', '.'));
  return Number.isFinite(parsed) ? parsed : 0;
};

const money = (value: number) => value.toFixed(2);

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


const shouldUseCostCenter = (accountCode: string) => {
  const first = normalizeAccount(accountCode).charAt(0);
  // Ventas: se permite centro de costo en ingresos clase 4 PUC colombiano.
  // No se fuerza centro de costo en CxC 130505 ni IVA 240805.
  return first === '4';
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

const normalizeLineType = (value?: string): SaleLineType => {
  const clean = String(value || '').toUpperCase();
  if (clean === 'ROUNDING') return 'ROUNDING';
  if (clean === 'PRIOR_BALANCE') return 'PRIOR_BALANCE';
  if (clean === 'ADVANCE_PAYMENT') return 'ADVANCE_PAYMENT';
  if (clean === 'LATE_FEE') return 'LATE_FEE';
  if (clean === 'TAX') return 'TAX';
  if (clean === 'RECEIVABLE') return 'RECEIVABLE';
  if (clean === 'RETE_ICA') return 'RETE_ICA';
  if (clean === 'RETE_FUENTE') return 'RETE_FUENTE';
  if (clean === 'RETE_IVA') return 'RETE_IVA';
  return 'REVENUE';
};

const shouldBypassReview = (item: Pick<SaleItem, 'description' | 'code' | 'lineSubtotal' | 'accountCode' | 'lineType'>) => {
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

const classifySaleItem = (description: string, customerName = '') => {
  const text = `${description} ${customerName}`.toUpperCase();

  if (isRoundingLine(description)) {
    return { accountCode: ROUNDING_INCOME_ACCOUNT, accountName: 'Ajuste por redondeo favorable', taxTreatment: 'Redondeo monetario de venta. No integra base imponible si solo es ajuste de centavos.', aiConfidence: 0.99, aiReason: 'Línea técnica de redondeo de venta.', requiresReview: false };
  }
  if (/DESCUENTO|BONIFICACION|BONIFICACIÓN|DSCTO|REBAJA|DEVOLUCION|DEVOLUCIÓN/.test(text)) {
    return { accountCode: '4175', accountName: 'Devoluciones en ventas', taxTreatment: 'Descuento o devolución de venta. Revisar nota de crédito si corresponde.', aiConfidence: 0.86, aiReason: 'Descuento/bonificación/devolución detectada.', requiresReview: true };
  }
  if (/ANTICIPO|ADELANTO|PAGO\s+A\s+CUENTA|COBRO\s+ANTICIPADO/.test(text)) {
    return { accountCode: '2805', accountName: 'Anticipos y avances recibidos (clientes)', taxTreatment: 'Anticipo de cliente. Revisar devengo, comprobante y aplicación posterior.', aiConfidence: 0.82, aiReason: 'Anticipo/cobro a cuenta detectado.', requiresReview: true };
  }
  if (/MERCADERIA|MERCADERÍA|PRODUCTO|BIEN|EQUIPO|ARTICULO|ARTÍCULO|MATERIAL|SUMINISTRO|STOCK/.test(text)) {
    return { accountCode: DEFAULT_GOODS_REVENUE_ACCOUNT, accountName: 'Venta de mercaderías', taxTreatment: 'Ingreso por venta de bienes. Debe amarrar a kardex y costo de ventas si aplica.', aiConfidence: 0.92, aiReason: 'Venta de bienes/mercaderías identificada.', requiresReview: false };
  }
  if (/SERVICIO|MANTENIMIENTO|SOPORTE|CONSULTORIA|CONSULTORÍA|ASESORIA|ASESORÍA|HONORARIO|SUSCRIPCION|SUSCRIPCIÓN/.test(text)) {
    return { accountCode: DEFAULT_SERVICE_REVENUE_ACCOUNT, accountName: 'Prestación de servicios', taxTreatment: 'Ingreso por prestación de servicios gravado con IVA si corresponde; reconocer según devengo.', aiConfidence: 0.94, aiReason: 'Venta de servicios identificada.', requiresReview: false };
  }
  if (/ALQUILER|ARRENDAMIENTO|RENTA/.test(text)) {
    return { accountCode: '4155', accountName: 'Ingresos por arrendamientos (actividades inmobiliarias)', taxTreatment: 'Ingreso por arrendamiento. Revisar contrato, devengo, IVA y retención en la fuente si corresponde.', aiConfidence: 0.90, aiReason: 'Arrendamiento/alquiler detectado.', requiresReview: false };
  }
  if (/INTERES|INTERÉS|MORA|PENALIDAD|RECARGO/.test(text)) {
    return { accountCode: '421001', accountName: 'Ingresos financieros - intereses', taxTreatment: 'Interés, mora o penalidad. Revisar afectación tributaria y sustento contractual.', aiConfidence: 0.84, aiReason: 'Interés/mora/penalidad detectada.', requiresReview: true };
  }

  return { accountCode: DEFAULT_SERVICE_REVENUE_ACCOUNT, accountName: 'Prestación de servicios por clasificar', taxTreatment: 'Ingreso por venta pendiente de clasificar. Revisar naturaleza de la operación antes de cerrar periodo.', aiConfidence: 0.60, aiReason: 'No se identificó una regla específica; se usa ingreso por servicios como fallback.', requiresReview: true };
};

const createSaleItem = (costCenter = DEFAULT_COST_CENTER): SaleItem => ({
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
  lineType: 'REVENUE',
  requiresSupport: true,
  warehouseId: '',
  taxRate: '19',
  taxCategory: 'GRAVADO',
  inventoryTracked: false,
});

export const SaleFormEnterprise = ({ form, onFormChange, tenantId, onClose, onSubmit }: SaleFormEnterpriseProps) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [items, setItems] = useState<SaleItem[]>([]);
  const [products, setProducts] = useState<SaleProduct[]>([]);
  const [warehouses, setWarehouses] = useState<SaleWarehouse[]>([]);
  const [stockBalances, setStockBalances] = useState<SaleStockBalance[]>([]);
  const [selectedWarehouseId, setSelectedWarehouseId] = useState('');
  const [catalogError, setCatalogError] = useState('');
  const [paymentMethod, setPaymentMethod] = useState<SaleSubmitPayload['paymentMethod']>('CREDIT');
  const [paymentAccountCode, setPaymentAccountCode] = useState('');
  const [treasuryAccounts, setTreasuryAccounts] = useState<Array<{ ledger_account_code: string; bank_code: string; account_number: string }>>([]);
  const [retentions, setRetentions] = useState({ reteFuente: '0.00', reteIva: '0.00', reteIca: '0.00' });
  const [customerName, setCustomerName] = useState('');
  const [issueDate, setIssueDate] = useState(() => new Date().toLocaleDateString('en-CA', { timeZone: 'America/Bogota' }));
  const [isAutoIva, setIsAutoIva] = useState(true);
  const [isPosting, setIsPosting] = useState(false);
  const [isReadingAi, setIsReadingAi] = useState(false);
  const [selectedFileName, setSelectedFileName] = useState('');
  const [rucState, setNitState] = useState<RucValidationState>('idle');
  const [rucMessage, setNitMessage] = useState('Pendiente de validación externa');
  const [status, setStatus] = useState('');
  const [aiWarnings, setAiWarnings] = useState<string[]>([]);
  const [explicitAccountLines, setExplicitAccountLines] = useState<ExplicitAccountLine[]>([]);
  const [aiTotalReadFromDocument, setAiTotalReadFromDocument] = useState('');
  const [aiReconciliationStatus, setAiReconciliationStatus] = useState('');
  const [aiReconciliationDifference, setAiReconciliationDifference] = useState('');
  const [aiTaxWarnings, setAiTaxWarnings] = useState<string[]>([]);
  const [aiLegalWarnings, setAiLegalWarnings] = useState<string[]>([]);
  const [aiAccountingWarnings, setAiAccountingWarnings] = useState<string[]>([]);
  const [showGuide, setShowGuide] = useState(false);
  const [showModify, setShowModify] = useState(false);
  const [modifyReason, setModifyReason] = useState('');
  const [modifyDetail, setModifyDetail] = useState('');

  useEffect(() => {
    if (!tenantId) return;
    let alive = true;
    getAuthToken().then(token => fetch('/api/v1/finance/treasury/accounts', {
      headers: { Authorization: `Bearer ${token}`, 'X-Tenant-Id': tenantId },
    })).then(async response => response.ok ? response.json() : [])
      .then(rows => {
        if (!alive || !Array.isArray(rows)) return;
        setTreasuryAccounts(rows);
        if (!paymentAccountCode && rows.length) setPaymentAccountCode(String(rows[0].ledger_account_code || ''));
      }).catch(() => { if (alive) setTreasuryAccounts([]); });
    return () => { alive = false; };
  }, [tenantId]);
  useEffect(() => {
    if (paymentMethod === 'CASH') setPaymentAccountCode('110505');
    if ((paymentMethod === 'BANK' || paymentMethod === 'TRANSFER') && treasuryAccounts.length && !treasuryAccounts.some(account => account.ledger_account_code === paymentAccountCode)) {
      setPaymentAccountCode(treasuryAccounts[0].ledger_account_code);
    }
  }, [paymentMethod, treasuryAccounts]);

  useEffect(() => {
    let alive = true;
    const loadCatalog = async () => {
      try {
        const token = await getAuthToken();
        if (!token) throw new Error('No hay sesión activa para cargar productos y almacenes.');
        const headers = { Authorization: `Bearer ${token}`, 'X-Tenant-Id': tenantId || '' };
        const [productResponse, warehouseResponse, balanceResponse] = await Promise.all([
          fetch('/api/v1/inventory/products?limit=500&active_only=true', { headers }),
          fetch('/api/v1/inventory/warehouses?limit=100', { headers }),
          fetch('/api/v1/inventory/balances', { headers }),
        ]);
        if (!productResponse.ok || !warehouseResponse.ok || !balanceResponse.ok) throw new Error('No se pudo cargar catálogo, almacenes o existencias.');
        const [productRows, warehouseRows, balanceRows] = await Promise.all([productResponse.json(), warehouseResponse.json(), balanceResponse.json()]);
        if (!alive) return;
        setProducts(Array.isArray(productRows) ? productRows : []);
        const rows = Array.isArray(warehouseRows) ? warehouseRows : [];
        setWarehouses(rows);
        setStockBalances(Array.isArray(balanceRows) ? balanceRows : []);
        setSelectedWarehouseId((current) => current || rows[0]?.id || '');
        setCatalogError('');
      } catch (error) {
        if (alive) setCatalogError(error instanceof Error ? error.message : 'Error al cargar catálogo.');
      }
    };
    void loadCatalog();
    return () => { alive = false; };
  }, [tenantId]);

  const [guide, setGuide] = useState<GuideForm>({
    serie: 'T001',
    number: '',
    transferDate: '',
    motivoTraslado: 'VENTA',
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
  const subtotal = subtotalItems;
  const iva = items.reduce((sum, item) => sum + toNumber(item.ivaAmount), 0);
  const total = subtotal + iva;

  const groupedLines = useMemo(() => {
    const map = new Map<string, { accountCode: string; accountName: string; costCenter: string; amount: number; taxTreatment: string }>();
    items.forEach((item) => {
      if (!item.accountCode) return;
      const accountCode = normalizeAccount(item.accountCode);
      const costCenter = shouldUseCostCenter(accountCode) ? normalizeCostCenter(item.costCenter || form.costCenter) : '-';
      const key = `${accountCode}|${costCenter}`;
      const current = map.get(key);
      if (current) current.amount += toNumber(item.lineSubtotal);
      else map.set(key, {
        accountCode,
        accountName: item.accountName,
        costCenter,
        amount: toNumber(item.lineSubtotal),
        taxTreatment: item.taxTreatment,
      });
    });
    return Array.from(map.values());
  }, [items, form.costCenter]);

  const accountingLines = useMemo<ExplicitAccountLine[]>(() => {
    if (explicitAccountLines.length > 0) {
      return explicitAccountLines;
    }

    const settlementAccounts = {
      CREDIT: [RECEIVABLE_ACCOUNT, RECEIVABLE_NAME],
      CASH: [paymentAccountCode || '110505', 'Caja general'],
      BANK: [paymentAccountCode || '111005', 'Bancos nacionales'],
      TRANSFER: [paymentAccountCode || '111005', 'Bancos nacionales'],
    } as const;
    const [settlementCode, settlementName] = settlementAccounts[paymentMethod];
    const retenFuente = toNumber(retentions.reteFuente);
    const reteIva = toNumber(retentions.reteIva);
    const reteIca = toNumber(retentions.reteIca);
    return [
      {
        accountCode: settlementCode,
        accountName: settlementName,
        costCenter: '-',
        debit: money(total - retenFuente - reteIva - reteIca),
        credit: '0.00',
        lineType: 'RECEIVABLE' as SaleLineType,
        taxTreatment: paymentMethod === 'CREDIT' ? 'Cuenta por cobrar comercial.' : 'Recaudo contado en caja o banco.',
      },
      { accountCode: '135515', accountName: 'Retención en la fuente a favor', costCenter: '-', debit: money(retenFuente), credit: '0.00', lineType: 'RETE_FUENTE' as SaleLineType, taxTreatment: 'Retención practicada por el cliente.' },
      { accountCode: '135517', accountName: 'IVA retenido a favor', costCenter: '-', debit: money(reteIva), credit: '0.00', lineType: 'RETE_IVA' as SaleLineType, taxTreatment: 'Retención practicada por el cliente.' },
      { accountCode: '135518', accountName: 'ICA retenido a favor', costCenter: '-', debit: money(reteIca), credit: '0.00', lineType: 'RETE_ICA' as SaleLineType, taxTreatment: 'Retención practicada por el cliente.' },
      ...groupedLines.map((line) => ({
        accountCode: line.accountCode,
        accountName: line.accountName,
        costCenter: shouldUseCostCenter(line.accountCode) ? normalizeCostCenter(line.costCenter) : '-',
        debit: '0.00',
        credit: money(line.amount),
        lineType: 'REVENUE' as SaleLineType,
        taxTreatment: line.taxTreatment,
      })),
      {
        accountCode: SALES_IGV_ACCOUNT,
        accountName: SALES_IGV_NAME,
        costCenter: '-',
        debit: '0.00',
        credit: money(iva),
        lineType: 'TAX' as SaleLineType,
        taxTreatment: 'IVA débito fiscal por venta. Se reconoce como tributo por pagar.',
      },
    ].filter((line) => toNumber(line.debit) !== 0 || toNumber(line.credit) !== 0);
  }, [explicitAccountLines, groupedLines, iva, total, paymentMethod, paymentAccountCode, retentions]);

  const accountsToUpsert = useMemo(() => {
    const map = new Map<string, SaleSubmitPayload['accountsToUpsert'][number]>();
    accountingLines.forEach((line) => {
      if (!line.accountCode) return;
      map.set(line.accountCode, {
        accountCode: line.accountCode,
        accountName: line.accountName || 'Cuenta por clasificar',
        accountClass: accountClassName(line.accountCode),
        nature: accountNature(line.accountCode),
        taxTreatment: line.taxTreatment,
        requiresReview: line.accountCode === ROUNDING_EXPENSE_ACCOUNT && line.lineType !== 'ROUNDING',
      });
    });
    map.set(SALES_IGV_ACCOUNT, {
      accountCode: SALES_IGV_ACCOUNT,
      accountName: SALES_IGV_NAME,
      accountClass: accountClassName(SALES_IGV_ACCOUNT),
      nature: 'CREDIT',
      taxTreatment: 'IVA débito fiscal por venta. Se reconoce como tributo por pagar.',
      requiresReview: false,
    });
    map.set(RECEIVABLE_ACCOUNT, {
      accountCode: RECEIVABLE_ACCOUNT,
      accountName: RECEIVABLE_NAME,
      accountClass: accountClassName(RECEIVABLE_ACCOUNT),
      nature: 'DEBIT',
      taxTreatment: 'Cuenta por cobrar comercial por comprobante emitido.',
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
    return Array.from(codes).map((code) => ({ code, name: code, source: 'SALE_FORM' as const }));
  }, [items, form.costCenter, accountingLines]);

  const updateField = (key: keyof SaleFormData, value: string) => {
    const next = { ...form, [key]: value };

    if (key === 'subtotal' && isAutoIva) {
      next.iva = money(toNumber(value) * 0.19);
    }

    if (key === 'costCenter') {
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

  const updateItem = (id: string, key: keyof SaleItem, value: string) => {
    setItems((prev) =>
      prev.map((item) => {
        if (item.id !== id) return item;
        const next = { ...item, [key]: value };

        if (key === 'quantity' || key === 'unitPrice') {
          next.lineSubtotal = money(toNumber(next.quantity) * toNumber(next.unitPrice));
          next.ivaAmount = next.taxCategory === 'GRAVADO' ? money(toNumber(next.lineSubtotal) * toNumber(next.taxRate) / 100) : '0.00';
          next.totalLine = money(toNumber(next.lineSubtotal) + toNumber(next.ivaAmount));
        }

        if (key === 'lineSubtotal') {
          next.ivaAmount = next.taxCategory === 'GRAVADO' ? money(toNumber(value) * toNumber(next.taxRate) / 100) : '0.00';
          next.totalLine = money(toNumber(value) + toNumber(next.ivaAmount));
        }

        if (key === 'taxCategory') {
          next.taxable = value === 'GRAVADO';
          if (!next.taxable) next.taxRate = '0';
          else if (toNumber(next.taxRate) === 0) next.taxRate = '19';
          next.ivaAmount = next.taxable ? money(toNumber(next.lineSubtotal) * toNumber(next.taxRate) / 100) : '0.00';
          next.totalLine = money(toNumber(next.lineSubtotal) + toNumber(next.ivaAmount));
        }
        if (key === 'taxRate') {
          next.ivaAmount = next.taxCategory === 'GRAVADO' ? money(toNumber(next.lineSubtotal) * toNumber(value) / 100) : '0.00';
          next.totalLine = money(toNumber(next.lineSubtotal) + toNumber(next.ivaAmount));
        }

        if (key === 'accountCode') {
          next.accountCode = normalizeAccount(value);
        }

        if (key === 'costCenter') {
          next.costCenter = normalizeCostCenter(value);
        }

        if (key === 'description') {
          const c = classifySaleItem(value, customerName);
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
                  : 'REVENUE';
          next.taxable = next.lineType === 'REVENUE';
          next.requiresSupport = c.requiresReview;
          next.ivaAmount = next.taxable ? next.ivaAmount : '0.00';
          next.costCenter = next.lineType === 'PRIOR_BALANCE' || next.lineType === 'ADVANCE_PAYMENT'
            ? '-'
            : normalizeCostCenter(form.costCenter || next.costCenter || DEFAULT_COST_CENTER);
        }

        return next;
      }),
    );
  };

  const addItem = () => setItems((prev) => [...prev, createSaleItem(form.costCenter)]);
  const removeItem = (id: string) => setItems((prev) => prev.filter((item) => item.id !== id));

  const applyGeminiPayload = (payload: GeminiSaleResponse) => {
    const nextSerie = payload.serie || form.serie || '';
    const nextNumber = payload.number || form.number || '';
    const nextCustomerRuc = payload.customer_nit || form.customerNit || '';
    const nextCustomerName = payload.customer_name || customerName || '';
    const nextCostCenter = normalizeCostCenter(payload.cost_center || form.costCenter || DEFAULT_COST_CENTER);

    const rawItems = Array.isArray(payload.items)
      ? payload.items
      : Array.isArray(payload.line_items)
        ? payload.line_items
        : [];

    const mappedItems = rawItems.map((raw) => {
      const description = String(raw.description || raw.product_description || raw.name || '').trim();
      const fallback = classifySaleItem(description, nextCustomerName);
      const qty = toNumber(raw.quantity ?? raw.qty ?? 1) || 1;
      const unitPrice = toNumber(raw.unit_price ?? raw.unitPrice ?? raw.price ?? 0);
      const lineSubtotal = toNumber(raw.line_subtotal ?? raw.lineSubtotal ?? raw.subtotal ?? qty * unitPrice);
      const accountCode = normalizeAccount(String(raw.account_code || raw.accountCode || fallback.accountCode));
      const aiConfidence = Number(raw.ai_confidence ?? fallback.aiConfidence);

      const lineType = normalizeLineType(String(raw.line_type || ''));
      const detectedLineType: SaleLineType = lineType !== 'REVENUE'
        ? lineType
        : isRoundingLine(description, String(raw.code || ''))
          ? 'ROUNDING'
          : isPriorDebtLine(description, String(raw.code || ''))
            ? 'PRIOR_BALANCE'
            : isAdvanceOrCreditLine(description, String(raw.code || ''))
              ? 'ADVANCE_PAYMENT'
              : isLateFeeLine(description, String(raw.code || ''))
                ? 'LATE_FEE'
                : 'REVENUE';

      const requiresSupport = Boolean(raw.requires_support ?? fallback.requiresReview);
      const requiresReview = shouldBypassReview({
        description,
        code: String(raw.code || ''),
        lineSubtotal: money(lineSubtotal),
        accountCode,
        lineType: detectedLineType,
      })
        ? false
        : Boolean(requiresSupport || aiConfidence < 0.8 || (accountCode === ROUNDING_EXPENSE_ACCOUNT && detectedLineType !== 'ROUNDING'));

      return {
        id: newId(),
        code: String(raw.code || raw.product_code || raw.sku || ''),
        description,
        unit: String(raw.unit || 'UND'),
        quantity: money(qty),
        unitPrice: money(unitPrice),
        lineSubtotal: money(lineSubtotal),
        accountCode,
        accountName: String(raw.account_name || raw.accountName || fallback.accountName),
        costCenter: detectedLineType === 'PRIOR_BALANCE' || detectedLineType === 'ADVANCE_PAYMENT'
          ? '-'
          : normalizeCostCenter(raw.cost_center || raw.costCenter || nextCostCenter),
        taxTreatment: String(raw.tax_treatment || raw.taxTreatment || fallback.taxTreatment),
        aiReason: String(raw.ai_reason || fallback.aiReason),
        aiConfidence,
        requiresReview,
        taxable: Boolean(raw.taxable ?? detectedLineType === 'REVENUE'),
        ivaAmount: money(toNumber(raw.iva_amount ?? raw.ivaAmount ?? (detectedLineType === 'REVENUE' ? lineSubtotal * 0.19 : 0))),
        totalLine: money(toNumber(raw.total_line ?? raw.totalLine ?? (lineSubtotal + toNumber(raw.iva_amount ?? raw.ivaAmount ?? 0)))),
        lineType: detectedLineType,
        requiresSupport,
      };
    });

    const mappedAccountLines: ExplicitAccountLine[] = (payload.account_lines || []).map((raw) => ({
      accountCode: normalizeAccount(String(raw.account_code || '')),
      accountName: String(raw.account_name || 'Cuenta por clasificar'),
      costCenter: String(raw.cost_center || '-').toUpperCase(),
      debit: money(toNumber(raw.debit || 0)),
      credit: money(toNumber(raw.credit || 0)),
      lineType: normalizeLineType(String(raw.line_type || 'REVENUE')),
      taxTreatment: String(raw.tax_treatment || ''),
      auditNote: String(raw.audit_note || ''),
    })).filter((line) => line.accountCode && (toNumber(line.debit) !== 0 || toNumber(line.credit) !== 0));

    const mergedWarnings = [
      ...(payload.warnings || []),
      ...(payload.audit_metadata?.ocr_warnings || []),
      ...(payload.audit_metadata?.reconciliation_notes || []),
    ];

    const normalizedIssueDate = normalizeDate(payload.issue_date);
    if (normalizedIssueDate) setIssueDate(normalizedIssueDate);
    setCustomerName(nextCustomerName);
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
      customerNit: nextCustomerRuc,
      subtotal: money(toNumber(payload.subtotal ?? (payload as any).taxable_base ?? mappedItems.reduce((a, i) => a + toNumber(i.lineSubtotal), 0))),
      iva: money(toNumber(payload.iva ?? mappedItems.reduce((a, i) => a + toNumber(i.ivaAmount), 0))),
      revenueAccount: normalizeAccount(String(payload.revenue_account || mappedItems[0]?.accountCode || form.revenueAccount || '4135')),
      costCenter: nextCostCenter,
    });

    setIsAutoIva(false);
    setStatus('Factura de venta leída con Gemini. Datos cargados al formulario; revise cuenta, centro de costo, guía y conciliación antes de guardar.');
  };

  const readInvoiceWithGemini = async (file: File) => {
    setIsReadingAi(true);
    setSelectedFileName(file.name);
    setStatus('Leyendo factura con Gemini pixel por pixel...');
    setAiWarnings([]);

    try {
      const currentTenantId = tenantId || localStorage.getItem('tenant_id') || '11111111-1111-1111-1111-111111111111';

      const token = await getAuthToken();
      if (!token) throw new Error('Inicia sesión para procesar documentos.');
      const formData = new FormData();
      formData.append('file', file);

      const response = await fetch(`${API_BASE}/sales/process-ia`, {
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

      const payload = (await response.json()) as GeminiSaleResponse;
      applyGeminiPayload(payload);
    } catch (error) {
      setStatus(`No se pudo leer con Gemini. ${error instanceof Error ? error.message : 'Error desconocido'}`);
    } finally {
      setIsReadingAi(false);
    }
  };

  const validateNitExternally = async () => {
    if (!/^\d{11}$/.test(form.customerNit)) {
      setNitState('invalid');
      setNitMessage('NIT inválido: debe tener 11 dígitos.');
      return;
    }
    setNitState('validating');
    setNitMessage('Consultando servicio externo...');
    try {
      const response = await fetch(`https://api.api.dian.invalid/v2/DIAN/nit?numero=${form.customerNit}`);
      if (response.ok) {
        const data = await response.json();
        setCustomerName(data.razonSocial || data.nombre || customerName);
        setNitState('valid');
        setNitMessage('NIT validado. Razón social cargada si el servicio la devolvió.');
        return;
      }
      setNitState('unknown');
      setNitMessage('DIAN externo no disponible. Continuar con validación manual.');
    } catch {
      setNitState('unknown');
      setNitMessage('No se pudo validar externamente. Verifica red/CORS.');
    }
  };

  const openGuideFromInvoice = () => {
    setGuide((prev) => ({
      ...prev,
      transferDate: issueDate || prev.transferDate,
      motivoTraslado: 'VENTA',
      numeroBultos: String(Math.max(items.length, 1)),
    }));
    setShowGuide(true);
  };

  const validateBeforeSubmit = () => {
    if (!form.serie.trim()) return 'Falta serie.';
    if (!form.number.trim()) return 'Falta número.';
    if (!issueDate.trim()) return 'Falta fecha.';
    if (!/^\d{11}$/.test(form.customerNit)) return 'NIT cliente inválido.';
    if (!customerName.trim()) return 'Falta razón social cliente.';
    if (items.length === 0) return 'Agrega al menos un item.';
    if (total <= 0) return 'Total inválido.';
    if (Object.values(retentions).some((amount) => toNumber(amount) < 0)) return 'Las retenciones no pueden ser negativas.';
    if (Object.values(retentions).reduce((sum, amount) => sum + toNumber(amount), 0) > total) return 'Las retenciones superan el total de la factura.';

    if (showGuide) {
      if (!guide.transferDate.trim()) return 'Guía: falta fecha de traslado.';
      if (!guide.motivoTraslado.trim()) return 'Guía: falta motivo de traslado.';
      if (!guide.modalidadTransporte.trim()) return 'Guía: falta modalidad de transporte.';
      if (!guide.pesoBrutoTotal.trim() || toNumber(guide.pesoBrutoTotal) <= 0) return 'Guía: falta peso bruto total válido.';
      if (!guide.numeroBultos.trim() || toNumber(guide.numeroBultos) <= 0) return 'Guía: falta número de bultos válido.';
      if (!guide.partidaDireccion.trim()) return 'Guía: falta dirección de partida.';
      if (!guide.partidaDane.trim()) return 'Guía: falta código DANE de partida.';
      if (!guide.llegadaDireccion.trim()) return 'Guía: falta dirección de llegada.';
      if (!guide.llegadaDane.trim()) return 'Guía: falta código DANE de llegada.';

      if (guide.modalidadTransporte.toUpperCase() === 'PUBLICO') {
        if (!/^\d{11}$/.test(guide.transportistaNit)) return 'Guía: NIT transportista inválido.';
        if (!guide.transportistaRazonSocial.trim()) return 'Guía: falta razón social del transportista.';
      } else {
        if (!/^\d{8}$/.test(guide.conductorCedula)) return 'Guía: CEDULA conductor inválido.';
        if (!guide.conductorLicencia.trim()) return 'Guía: falta licencia del conductor.';
        if (!guide.placaVehiculo.trim()) return 'Guía: falta placa del vehículo.';
      }
    }

    const totalDebit = accountingLines.reduce((acc, line) => acc + toNumber(line.debit), 0);
    const totalCredit = accountingLines.reduce((acc, line) => acc + toNumber(line.credit), 0);
    if (Math.abs(totalDebit - totalCredit) > 0.01) return `Asiento descuadrado: Debe ${money(totalDebit)} != Haber ${money(totalCredit)}.`;

    for (const item of items) {
      if (!item.description.trim()) return 'Hay un item sin descripción.';
      if (!normalizeAccount(item.accountCode)) return `Item ${item.description}: falta cuenta contable.`;
      if (item.costCenter !== '-' && !normalizeCostCenter(item.costCenter)) return `Item ${item.description}: falta centro de costo.`;

      if (item.inventoryTracked && !selectedWarehouseId) return `Selecciona almacén de salida para ${item.description}.`;
    }
    return '';
  };

  const clearFormLabels = () => {
    setItems([]);
    setCustomerName('');
    setIssueDate(new Date().toLocaleDateString('en-CA', { timeZone: 'America/Bogota' }));
    setStatus('');
    setModifyReason('');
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
    onFormChange({ ...form, serie: '', number: '', customerNit: '', subtotal: '0.00', iva: '0.00', revenueAccount: '4135', costCenter: DEFAULT_COST_CENTER });
  };

  const handleSubmit = async () => {
    const error = validateBeforeSubmit();
    if (error) {
      setStatus(error);
      return;
    }

    const firstLine = groupedLines[0];
    const nextForm: SaleFormData = {
      ...form,
      subtotal: money(subtotal),
      iva: money(iva),
      revenueAccount: firstLine?.accountCode || normalizeAccount(form.revenueAccount) || DEFAULT_SERVICE_REVENUE_ACCOUNT,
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
      costCenter: item.costCenter === '-' ? '-' : normalizeCostCenter(item.costCenter || nextForm.costCenter),
      taxTreatment: item.taxTreatment,
      aiReason: item.aiReason,
      aiConfidence: item.aiConfidence,
      requiresReview: item.requiresReview,
      taxable: item.taxable,
      ivaAmount: item.ivaAmount,
      totalLine: item.totalLine,
      lineType: item.lineType,
      requiresSupport: item.requiresSupport,
      warehouseId: item.warehouseId || selectedWarehouseId,
      taxRate: item.taxRate,
      taxCategory: item.taxCategory,
      inventoryTracked: item.inventoryTracked,
    }));

    const submitPayload: SaleSubmitPayload = {
      form: nextForm,
      customerName,
      issueDate,
      subtotal: money(subtotal),
      iva: money(iva),
      total: money(total),
      paymentMethod,
      paymentAccountCode,
      retentions,
      items: normalizedItems,
      accountLines: accountingLines.map((line) => ({
        accountCode: line.accountCode,
        accountName: line.accountName,
        costCenter: line.costCenter,
        debit: line.debit,
        credit: line.credit,
        lineType: line.lineType,
        taxTreatment: line.taxTreatment,
        auditNote: line.auditNote,
      })),
      accountsToUpsert,
      costCentersToUpsert,
      guideRemission: showGuide ? {
        enabled: true,
        ...guide,
        sourceDocument: {
          serie: nextForm.serie,
          number: nextForm.number,
          issueDate,
          customerNit: nextForm.customerNit,
          customerName,
        },
        items: normalizedItems.map((item) => ({
          code: item.code,
          description: item.description,
          unit: item.unit,
          quantity: item.quantity,
        })),
      } : undefined,
      auditMetadata: {
        source: selectedFileName ? 'GEMINI' : 'MANUAL',
        selectedFileName,
        aiWarnings,
        modifyReason,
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

      setStatus(
        'Venta posteada. Se actualizó registro de ventas, CxC, IVA débito fiscal y asiento contable.'
      );

      // NO limpiar todavía hasta confirmar que todo funciona bien
      // clearFormLabels();
    } catch (error) {
      setStatus(
        `No se pudo guardar la venta. ${
          error instanceof Error ? error.message : 'Error desconocido'
        }`
      );
    } finally {
      setIsPosting(false);
    }
  };

  return (
    <div className="sheet-form" style={{ display: 'grid', gap: 14, maxHeight: '82vh', overflowY: 'auto', paddingRight: 6 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, alignItems: 'center' }}>
        <Text weight="semibold">Factura de venta | PUC, impuestos e inventario</Text>
        <div style={{ display: 'flex', gap: 8 }}>
          <Button appearance="secondary" onClick={openGuideFromInvoice}>Generar guía</Button>
          <Button appearance="secondary" onClick={() => setShowModify(true)}>Modificar</Button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
        <Field label="Serie"><Input value={form.serie} onChange={(_, d) => updateField('serie', d.value)} /></Field>
        <Field label="Número"><Input value={form.number} onChange={(_, d) => updateField('number', d.value)} /></Field>
        <Field label="Fecha"><Input type="date" value={issueDate} onChange={(_, d) => setIssueDate(d.value)} /></Field>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '220px 1fr', gap: 12 }}>
        <Field label="NIT cliente"><Input value={form.customerNit} onChange={(_, d) => updateField('customerNit', d.value)} contentAfter={<Search24Regular />} /></Field>
        <Field label="Razón social cliente"><Input value={customerName} onChange={(_, d) => setCustomerName(d.value)} /></Field>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '220px 1fr', gap: 12 }}>
        <Button appearance="secondary" onClick={validateNitExternally}>Validar NIT Externo</Button>
        <MessageBar intent={rucState === 'valid' ? 'success' : rucState === 'invalid' ? 'error' : 'info'}><MessageBarBody>{rucMessage}</MessageBarBody></MessageBar>
      </div>

      {catalogError && <MessageBar intent="error"><MessageBarBody>{catalogError}</MessageBarBody></MessageBar>}

      <div style={{ display: 'grid', gridTemplateColumns: paymentMethod === 'CREDIT' ? '1fr 1fr' : '1fr 1fr 1fr', gap: 12 }}>
        <Field label="Almacén de salida"><select value={selectedWarehouseId} onChange={(event) => {
          const warehouseId = event.target.value;
          setSelectedWarehouseId(warehouseId);
          setItems((current) => current.map((item) => item.inventoryTracked ? { ...item, warehouseId } : item));
        }} style={{ minHeight: 32, width: '100%' }}>
          <option value="">Selecciona almacén</option>
          {warehouses.map((warehouse) => <option key={warehouse.id} value={warehouse.id}>{warehouse.code} · {warehouse.name}</option>)}
        </select></Field>
        <Field label="Forma de pago"><select value={paymentMethod} onChange={(event) => setPaymentMethod(event.target.value as SaleSubmitPayload['paymentMethod'])} style={{ minHeight: 32, width: '100%' }}>
          <option value="CREDIT">Crédito · cartera</option><option value="CASH">Contado · caja</option><option value="BANK">Contado · banco</option><option value="TRANSFER">Transferencia</option>
        </select></Field>
        {paymentMethod === 'CASH' && <Field label="Cuenta de recaudo"><select value="110505" onChange={() => setPaymentAccountCode('110505')} style={{ minHeight: 32, width: '100%' }}><option value="110505">Caja general · 110505</option></select></Field>}
        {(paymentMethod === 'BANK' || paymentMethod === 'TRANSFER') && <Field label="Cuenta bancaria de recaudo"><select value={paymentAccountCode} onChange={event => setPaymentAccountCode(event.target.value)} style={{ minHeight: 32, width: '100%' }}><option value="">Seleccionar cuenta bancaria configurada</option>{treasuryAccounts.map(account => <option key={`${account.ledger_account_code}-${account.account_number}`} value={account.ledger_account_code}>Banco {account.bank_code} ····{account.account_number.slice(-4)} · {account.ledger_account_code}</option>)}</select></Field>}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12 }}>
        <Field label="ReteFuente practicada"><Input type="number" min="0" value={retentions.reteFuente} onChange={(_, data) => setRetentions((current) => ({ ...current, reteFuente: data.value }))} /></Field>
        <Field label="ReteIVA practicada"><Input type="number" min="0" value={retentions.reteIva} onChange={(_, data) => setRetentions((current) => ({ ...current, reteIva: data.value }))} /></Field>
        <Field label="ReteICA practicada"><Input type="number" min="0" value={retentions.reteIca} onChange={(_, data) => setRetentions((current) => ({ ...current, reteIca: data.value }))} /></Field>
      </div>

      <section className="dashboard-card" style={{ padding: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <Text weight="semibold">Detalle de Factura - Ventas</Text>
          <button className="btn-fluent-primary" type="button" onClick={addItem}>+ Agregar producto</button>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table className="erp-table" style={{ width: '100%', minWidth: 1320 }}>
            <thead>
              <tr>
                <th>Producto del almacén</th><th>Existencia</th><th>Unidad</th><th>Cant.</th><th>P. Unit.</th><th>Subtotal</th><th>Cuenta ingreso PUC</th><th>Centro costo</th><th>Tratamiento IVA</th><th>Almacén</th><th>Acc.</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr><td colSpan={11} style={{ textAlign: 'center', padding: 18, color: '#64748b' }}>Sin productos. Agrega una línea y selecciónala del catálogo.</td></tr>
              ) : items.map((item) => (
                <tr key={item.id}>
                  <td><select value={item.code} onChange={(event) => {
                    const product = products.find((row) => row.sku === event.target.value);
                    if (!product) { updateItem(item.id, 'code', ''); return; }
                    setItems((prev) => prev.map((line) => line.id === item.id ? {
                      ...line, code: product.sku, description: product.name, unit: product.unit_of_measure || 'UND',
                      accountCode: product.default_sales_account || '4135', accountName: `Ventas - ${product.name}`,
                      requiresReview: false, requiresSupport: false, warehouseId: selectedWarehouseId,
                      inventoryTracked: ['MERCADERIA', 'MATERIA_PRIMA', 'HERRAMIENTAS', 'INSUMOS', 'CONSUMIBLE'].includes(product.item_class.toUpperCase()),
                    } : line));
                  }} style={{ width: 245 }}>
                    <option value="">Selecciona producto…</option>
                    {products.map((product) => <option key={product.id} value={product.sku}>{product.sku} · {product.name}</option>)}
                  </select></td>
                  <td>{item.inventoryTracked ? (stockBalances.find((balance) => balance.product_id === products.find((product) => product.sku === item.code)?.id && balance.warehouse_id === (item.warehouseId || selectedWarehouseId))?.balance_qty ?? 0) : '—'}</td>
                  <td><input value={item.unit} onChange={(e) => updateItem(item.id, 'unit', e.target.value)} style={{ width: 60 }} /></td>
                  <td><input value={item.quantity} onChange={(e) => updateItem(item.id, 'quantity', e.target.value)} style={{ width: 70, textAlign: 'right' }} /></td>
                  <td><input value={item.unitPrice} onChange={(e) => updateItem(item.id, 'unitPrice', e.target.value)} style={{ width: 85, textAlign: 'right' }} /></td>
                  <td>{item.lineSubtotal}</td>
                  <td><input value={item.accountCode} onChange={(e) => updateItem(item.id, 'accountCode', e.target.value)} style={{ width: 80 }} /></td>
                  <td><input value={item.costCenter} onChange={(e) => updateItem(item.id, 'costCenter', e.target.value)} style={{ width: 90 }} /></td>
                  <td><select value={item.taxCategory} onChange={(event) => updateItem(item.id, 'taxCategory', event.target.value)} style={{ width: 100 }}><option value="GRAVADO">Gravado</option><option value="EXENTO">Exento</option><option value="EXCLUIDO">Excluido</option><option value="NO_SUJETO">No sujeto</option></select>{item.taxCategory === 'GRAVADO' && <select value={item.taxRate} onChange={(event) => updateItem(item.id, 'taxRate', event.target.value)} style={{ width: 60 }}><option value="19">19%</option><option value="5">5%</option></select>}</td>
                  <td>{warehouses.find((row) => row.id === (item.warehouseId || selectedWarehouseId))?.code || 'Sin almacén'}</td>
                  <td><Button appearance="secondary" onClick={() => removeItem(item.id)}>X</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="dashboard-card" style={{ padding: 12 }}>
        <Text weight="semibold">Asiento contable sugerido</Text>
        <Text size={200}>Al guardar, el backend calcula con el costo promedio del almacén el débito de costo de ventas y crédito de inventario. Si el saldo no tiene costo válido o no alcanza, cancela todo el guardado.</Text>
        <table className="erp-table" style={{ width: '100%', marginTop: 10 }}>
          <thead><tr><th>Cuenta</th><th>Descripción</th><th>Centro costo</th><th>Debe</th><th>Haber</th></tr></thead>
          <tbody>
            {accountingLines.map((line, index) => (
              <tr key={`${line.accountCode}-${line.costCenter}-${index}`}>
                <td>{line.accountCode}</td>
                <td>{line.accountName}</td>
                <td>{line.costCenter}</td>
                <td style={{ textAlign: 'right' }}>{line.debit}</td>
                <td style={{ textAlign: 'right' }}>{line.credit}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 12 }}>
        <Field label="Cuenta ingreso fallback"><Input value={form.revenueAccount} onChange={(_, d) => updateField('revenueAccount', d.value)} /></Field>
        <Field label="Centro costo general"><Input value={form.costCenter} onChange={(_, d) => updateField('costCenter', d.value)} /></Field>
        <Field label="Subtotal"><Input value={money(subtotal)} disabled /></Field>
        <Field label="IVA"><Input value={money(iva)} disabled={isAutoIva} onChange={(_, d) => updateField('iva', d.value)} /></Field>
      </div>

      <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12 }}>
        <input type="checkbox" checked={isAutoIva} onChange={(e) => setIsAutoIva(e.target.checked)} />
        IVA auto-calculado 19%
      </label>

      <Text weight="semibold">Total: $ {money(total)}</Text>

      {status && <MessageBar intent={status.includes('No se pudo') || status.includes('Falta') || status.includes('requiere') ? 'error' : 'success'}><MessageBarBody>{status}</MessageBarBody></MessageBar>}

      {showGuide && (
        <section className="dashboard-card" style={{ padding: 12, border: '2px solid #93c5fd' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Text weight="semibold">Guía de remisión remitente - Venta</Text>
            <Button appearance="secondary" onClick={() => setShowGuide(false)}>Cerrar guía</Button>
          </div>

          <Text size={200}>
            La guía se genera desde la venta. Completa traslado, punto de partida/llegada y datos del transportista o conductor.
          </Text>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 10, marginTop: 12 }}>
            <Field label="Serie guía">
              <Input value={guide.serie} onChange={(_, d) => setGuide((prev) => ({ ...prev, serie: d.value.toUpperCase() }))} />
            </Field>
            <Field label="Número guía">
              <Input value={guide.number} onChange={(_, d) => setGuide((prev) => ({ ...prev, number: d.value }))} />
            </Field>
            <Field label="Fecha traslado">
              <Input type="date" value={guide.transferDate} onChange={(_, d) => setGuide((prev) => ({ ...prev, transferDate: d.value }))} />
            </Field>
            <Field label="Motivo traslado">
              <Input value={guide.motivoTraslado} onChange={(_, d) => setGuide((prev) => ({ ...prev, motivoTraslado: d.value.toUpperCase() }))} />
            </Field>

            <Field label="Modalidad transporte">
              <Input value={guide.modalidadTransporte} onChange={(_, d) => setGuide((prev) => ({ ...prev, modalidadTransporte: d.value.toUpperCase() }))} placeholder="PUBLICO o PRIVADO" />
            </Field>
            <Field label="Peso bruto total">
              <Input value={guide.pesoBrutoTotal} onChange={(_, d) => setGuide((prev) => ({ ...prev, pesoBrutoTotal: d.value }))} />
            </Field>
            <Field label="Número bultos">
              <Input value={guide.numeroBultos} onChange={(_, d) => setGuide((prev) => ({ ...prev, numeroBultos: d.value }))} />
            </Field>
            <Field label="Placa vehículo">
              <Input value={guide.placaVehiculo} onChange={(_, d) => setGuide((prev) => ({ ...prev, placaVehiculo: d.value.toUpperCase() }))} />
            </Field>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 2fr 1fr', gap: 10, marginTop: 12 }}>
            <Field label="Dirección partida">
              <Input value={guide.partidaDireccion} onChange={(_, d) => setGuide((prev) => ({ ...prev, partidaDireccion: d.value }))} />
            </Field>
            <Field label="Código DANE partida">
              <Input value={guide.partidaDane} onChange={(_, d) => setGuide((prev) => ({ ...prev, partidaDane: d.value }))} />
            </Field>
            <Field label="Dirección llegada">
              <Input value={guide.llegadaDireccion} onChange={(_, d) => setGuide((prev) => ({ ...prev, llegadaDireccion: d.value }))} />
            </Field>
            <Field label="Código DANE llegada">
              <Input value={guide.llegadaDane} onChange={(_, d) => setGuide((prev) => ({ ...prev, llegadaDane: d.value }))} />
            </Field>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr 1fr 1fr', gap: 10, marginTop: 12 }}>
            <Field label="NIT transportista">
              <Input value={guide.transportistaNit} onChange={(_, d) => setGuide((prev) => ({ ...prev, transportistaNit: d.value.replace(/\D/g, '').slice(0, 11) }))} />
            </Field>
            <Field label="Razón social transportista">
              <Input value={guide.transportistaRazonSocial} onChange={(_, d) => setGuide((prev) => ({ ...prev, transportistaRazonSocial: d.value }))} />
            </Field>
            <Field label="CEDULA conductor">
              <Input value={guide.conductorCedula} onChange={(_, d) => setGuide((prev) => ({ ...prev, conductorCedula: d.value.replace(/\D/g, '').slice(0, 8) }))} />
            </Field>
            <Field label="Licencia conductor">
              <Input value={guide.conductorLicencia} onChange={(_, d) => setGuide((prev) => ({ ...prev, conductorLicencia: d.value.toUpperCase() }))} />
            </Field>
          </div>

          <table className="erp-table" style={{ width: '100%', marginTop: 12 }}>
            <thead>
              <tr><th>Código</th><th>Descripción</th><th>Unidad</th><th>Cantidad</th></tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={`guide-${item.id}`}>
                  <td>{item.code}</td>
                  <td>{item.description}</td>
                  <td>{item.unit}</td>
                  <td style={{ textAlign: 'right' }}>{item.quantity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

            {showModify && (
        <section className="dashboard-card" style={{ padding: 12, border: '2px solid #fbbf24' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Text weight="semibold">Solicitud de modificación controlada</Text>
            <Button appearance="secondary" onClick={() => setShowModify(false)}>Cerrar</Button>
          </div>
          <Field label="Qué se va a modificar"><Input value={modifyReason} onChange={(_, d) => setModifyReason(d.value)} placeholder="Ejemplo: cambiar cuenta, centro de costo, cliente, fecha..." /></Field>
          <label style={{ display: 'grid', gap: 4, fontSize: 12, fontWeight: 600 }}>
            Explicación / sustento tributario
            <textarea value={modifyDetail} onChange={(e) => setModifyDetail(e.target.value)} rows={4} style={{ resize: 'vertical', border: '1px solid #cbd5e1', borderRadius: 6, padding: 8 }} placeholder="Explica el motivo. Si el periodo ya fue declarado, debe sugerir nota de crédito, reversión o ajuste." />
          </label>
          <Button appearance="primary" onClick={() => setStatus('Modificación registrada para auditoría. Debe validarse antes de alterar libros o asientos.')}>Guardar explicación</Button>
        </section>
      )}

      <div className="sheet-footer" style={{ position: 'static', borderTop: 'none', padding: 0, marginTop: 8, display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
        <Button appearance="secondary" onClick={onClose}>Cancelar</Button>
        <button type="button" className="btn-fluent-primary" onClick={handleSubmit} disabled={isPosting}>{isPosting ? 'Posteando...' : 'Guardar y Postear'}</button>
      </div>
    </div>
  );
};

export default SaleFormEnterprise;










