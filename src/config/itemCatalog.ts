/**
 * CATÁLOGO MAESTRO DE ARTÍCULOS DE ALMACÉN — thin wrapper
 * Single source of truth: src/config/catalog.json
 * All derived fields (cta_name, gasto, gasto_name, nat_name, class_name)
 * are computed from the 5-part code: CTA-NAT-RUB-SEQQ-TK
 *
 * Código: CTA-NAT-RUB-SEQQ-TK
 *   CTA  = Cuenta PUC de inventario (4 dígitos, Decreto 2650/1993)
 *   NAT  = Naturaleza del bien (2 letras)
 *   RUB  = Rubro/industria (2 letras)
 *   SEQQ = Correlativo (4 dígitos)
 *   TK   = P(ermanente) | T(emporal) | F(ungible)
 *
 * Sincronizado con el backend: src/domain/item_catalog.py
 */

// ============================================================
// TIPOS
// ============================================================
export type Rubro =
  | 'GE' | 'MI' | 'CO' | 'FA' | 'CM' | 'DI'
  | 'AG' | 'PE' | 'SA' | 'HO' | 'TR' | 'EN'
  | 'TE' | 'RE' | 'ED';

export type TokenTipo = 'P' | 'T' | 'F';

export interface CatalogItem {
  code: string;           // Código único del artículo
  name: string;           // Nombre principal
  aliases: string[];      // Nombres alternativos (para detección IA)
  cta: string;            // Cuenta PUC inventario (Dr al comprar)
  cta_name: string;       // Nombre cuenta inventario
  gasto: string;          // Cuenta PUC gasto (Dr al consumir)
  gasto_name: string;     // Nombre cuenta gasto
  nat: string;            // Naturaleza (SU, MP, ME, etc.)
  nat_name: string;       // Descripción naturaleza
  tk: TokenTipo;          // P=Permanente T=Temporal F=Fungible
  unit: string;           // Unidad de medida DIAN
  rubros: Rubro[];        // Rubros que usan este artículo
  class_name: string;     // Clasificación PUC legible
  description?: string;   // Descripción técnica
  ai_keywords: string[];  // Palabras clave para detección IA
}

// ============================================================
// RUBROS — DEFINICIÓN
// ============================================================
export const RUBROS_DEF: Record<Rubro, { name: string; icon: string; color: string }> = {
  GE: { name: 'General (Todas las empresas)',    icon: '🏢', color: '#58a6ff' },
  MI: { name: 'Minería',                         icon: '⛏',  color: '#d4a017' },
  CO: { name: 'Construcción',                    icon: '🏗',  color: '#e36f2a' },
  FA: { name: 'Fabricación / Manufactura',       icon: '🏭',  color: '#3fb950' },
  CM: { name: 'Comercial / Ventas',              icon: '🛒',  color: '#a371f7' },
  DI: { name: 'Distribución / Logística',        icon: '🚚',  color: '#22d3ee' },
  AG: { name: 'Agropecuario',                    icon: '🌾',  color: '#84cc16' },
  PE: { name: 'Pesca / Acuicultura',             icon: '🎣',  color: '#06b6d4' },
  SA: { name: 'Salud / Farmacéutico',            icon: '🏥',  color: '#f43f5e' },
  HO: { name: 'Hostelería / Restaurantes',       icon: '🍽',  color: '#fb923c' },
  TR: { name: 'Transporte',                      icon: '🚛',  color: '#fbbf24' },
  EN: { name: 'Energía / Utilities',             icon: '⚡',  color: '#eab308' },
  TE: { name: 'Tecnología / TI',                icon: '💻',  color: '#8b5cf6' },
  RE: { name: 'Inmobiliaria / Real Estate',      icon: '🏠',  color: '#10b981' },
  ED: { name: 'Educación',                       icon: '📚',  color: '#6366f1' },
};

// ============================================================
// MAPA DE CUENTAS PUC — Colombia (Decreto 2650/1993)
// ============================================================
export const PUC_INVENTARIO: Record<string, string> = {
  '1405': 'Materias Primas',
  '1410': 'Productos en Proceso',
  '1430': 'Productos Terminados',
  '1435': 'Mercancías no Fabricadas por la Empresa',
  '1504': 'Terrenos',
  '1508': 'Construcciones y Edificaciones',
  '1516': 'Maquinaria y Equipo',
  '1520': 'Equipo de Oficina',
  '1524': 'Equipo de Computación y Comunicación',
  '1528': 'Equipo de Transporte, Tracción y Elevación',
};

export const PUC_GASTO: Record<string, string> = {
  '519505': 'Útiles, papelería y fotocopias',
  '519515': 'Combustibles y lubricantes',
  '519595': 'Otros gastos diversos',
  '514505': 'Repuestos y accesorios',
  '513506': 'Acueducto y alcantarillado',
  '513530': 'Energía eléctrica',
  '513540': 'Teléfono',
  '513595': 'Internet y comunicaciones',
  '516010': 'Depreciación - maquinaria y equipo',
  '516015': 'Depreciación - equipo de oficina y computación',
  '516025': 'Depreciación - equipo de transporte',
  '516030': 'Depreciación - herramientas',
  '613505': 'Costo de ventas - mercancías',
  '710501': 'Costo de producción - materias primas',
};

// ============================================================
// DERIVATION MAPS — sincronizado con src/domain/item_catalog.py
// ============================================================
const NAT_TO_GASTO: Record<string, string> = {
  'SU': '519505', 'CO': '519515', 'EP': '519595', 'LI': '519505',
  'GA': '519505', 'TI': '519505', 'AG': '519505', 'AL': '519505',
  'HM': '519595', 'FE': '519595',
  'MP': '710501', 'MC': '710501', 'MF': '710501', 'MM': '710501', 'MA': '710501',
  'ME': '613505', 'MD': '613505',
  'RM': '514505', 'RE': '514505', 'RN': '514505', 'RI': '514505',
  'MQ': '516010', 'EQ': '516015', 'VH': '516025', 'MU': '516015',
  'HT': '516030', 'HE': '516030',
  'EX': '519515', 'QU': '519595', 'EC': '513530', 'CB': '519515',
};

const NAT_NAMES: Record<string, string> = {
  'SU': 'Suministro Oficina', 'CO': 'Combustible', 'EP': 'EPP Seguridad',
  'LI': 'Limpieza e Higiene', 'GA': 'Gas Industrial', 'TI': 'Suministro TI',
  'AG': 'Agroquímico', 'AL': 'Alimento Insumo', 'HM': 'Herramienta Manual',
  'FE': 'Suministro Ferretería',
  'MP': 'Materia Prima Manufact.', 'MC': 'Mat. Construcción',
  'MF': 'Mat. Forestal/Madera', 'MM': 'Mineral', 'MA': 'Mat. Auxiliar Producción',
  'ME': 'Mercadería', 'MD': 'Mercadería Distribución',
  'RM': 'Repuesto Mecánico', 'RE': 'Repuesto Eléctrico',
  'RN': 'Repuesto Neumático', 'RI': 'Repuesto Informático',
  'MQ': 'Maquinaria', 'EQ': 'Equipo Cómputo', 'VH': 'Vehículo',
  'MU': 'Mueble/Enser', 'HT': 'Herramienta Temporal', 'HE': 'Herramienta Permanente',
  'EX': 'Explosivo', 'QU': 'Químico Industrial', 'EC': 'Envase', 'CB': 'Embalaje Cartón',
};

const NAT_TO_CLASS_TS: Record<string, string> = {
  'SU': 'Suministros', 'CO': 'Suministros', 'EP': 'Suministros',
  'LI': 'Suministros', 'GA': 'Suministros', 'TI': 'Suministros',
  'AG': 'Suministros', 'AL': 'Suministros', 'HM': 'Suministros', 'FE': 'Suministros',
  'MP': 'Materias Primas', 'MC': 'Materias Primas', 'MF': 'Materias Primas',
  'MM': 'Materias Primas', 'MA': 'Materiales Auxiliares', 'ME': 'Mercaderías',
  'MD': 'Mercaderías',
  'RM': 'Repuestos', 'RE': 'Repuestos', 'RN': 'Repuestos', 'RI': 'Repuestos',
  'MQ': 'Activo Fijo', 'EQ': 'Activo Fijo', 'VH': 'Activo Fijo',
  'MU': 'Activo Fijo', 'HT': 'Activo Fijo', 'HE': 'Activo Fijo',
  'EX': 'Suministros', 'QU': 'Suministros', 'EC': 'Envases', 'CB': 'Embalajes',
};

// Special gasto overrides (CTA wins over NAT for these accounts)
const GASTO_OVERRIDES: Record<string, string> = {
  '1430': '613505',
  '1405': '710501',
  '1516': '516010', '1528': '516025', '1524': '516015', '1560': '516030',
};

const ALL_RUBROS: Rubro[] = ['GE','MI','CO','FA','CM','DI','AG','PE','SA','HO','TR','EN','TE','RE','ED'];

interface CompactItem {
  c: string;
  n: string;
  a?: string[];
  u: string;
  r: Rubro[] | 'ALL';
  k: string[];
}

function expandItem(item: CompactItem): CatalogItem {
  const parts = item.c.split('-');
  const cta = parts[0], nat = parts[1], tk = parts[4] as TokenTipo;
  const gasto = GASTO_OVERRIDES[cta] ?? NAT_TO_GASTO[nat] ?? '519595';
  return {
    code: item.c,
    name: item.n,
    aliases: item.a ?? [],
    cta,
    cta_name: PUC_INVENTARIO[cta] ?? cta,
    gasto,
    gasto_name: PUC_GASTO[gasto] ?? gasto,
    nat,
    nat_name: NAT_NAMES[nat] ?? nat,
    tk,
    unit: item.u,
    rubros: item.r === 'ALL' ? ALL_RUBROS : item.r,
    class_name: NAT_TO_CLASS_TS[nat] ?? 'Suministros',
    ai_keywords: item.k,
  };
}

import COMPACT_CATALOG from './catalog.json';
export const CATALOG: CatalogItem[] = (COMPACT_CATALOG as CompactItem[]).map(expandItem);

// ============================================================
// FUNCIONES DE BÚSQUEDA Y MATCHING
// ============================================================

/** Filtra el catálogo por rubro(s) */
export function getCatalogByRubro(rubros: Rubro[]): CatalogItem[] {
  return CATALOG.filter(item => item.rubros.some(r => rubros.includes(r)));
}

/** Filtra por cuenta PUC de inventario */
export function getCatalogByCta(cta: string): CatalogItem[] {
  return CATALOG.filter(item => item.cta === cta);
}

/** Matching IA: dada una descripción de factura, encuentra el artículo más cercano */
export function matchCatalogItem(
  description: string,
  accountCode?: string,
  rubro?: Rubro,
): CatalogItem | null {
  const desc = description.toLowerCase();
  const pool = rubro
    ? CATALOG.filter(i => i.rubros.includes(rubro) || i.rubros.includes('GE'))
    : CATALOG;

  let best: CatalogItem | null = null;
  let bestScore = 0;

  for (const item of pool) {
    if (accountCode && item.cta !== accountCode.slice(0, 4) && item.cta !== accountCode) continue;

    let score = 0;
    for (const kw of item.ai_keywords) {
      const kwl = kw.toLowerCase();
      if (desc.includes(kwl)) {
        score += kwl.includes(' ') ? 4 : 2;
      }
    }
    for (const alias of item.aliases) {
      if (desc.includes(alias.toLowerCase())) score += 5;
    }
    if (desc.includes(item.name.toLowerCase())) score += 8;

    if (score > bestScore) {
      bestScore = score;
      best = item;
    }
  }

  return bestScore >= 2 ? best : null;
}

/** Genera el siguiente código secuencial para una CTA+NAT+RUB dado */
export function generateNextCode(
  existingCodes: string[],
  cta: string,
  nat: string,
  rub: string,
  tk: TokenTipo,
): string {
  const prefix = `${cta}-${nat}-${rub}-`;
  const existing = existingCodes
    .filter(c => c.startsWith(prefix))
    .map(c => parseInt(c.slice(prefix.length, prefix.length + 4)) || 0);
  const next = (Math.max(0, ...existing) + 1).toString().padStart(4, '0');
  return `${prefix}${next}-${tk}`;
}

/** Retorna todas las cuentas PUC presentes en el catálogo para un rubro */
export function getCtasForRubro(rubro: Rubro): string[] {
  const ctas = new Set<string>();
  CATALOG.filter(i => i.rubros.includes(rubro)).forEach(i => ctas.add(i.cta));
  return Array.from(ctas).sort();
}