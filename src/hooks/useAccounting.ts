import { useCallback, useRef } from 'react';

type LedgerLine = {
  account: string;
  debit: number;
  credit: number;
  cost_center?: string;
};

type PostEntryPayload = {
  date: string;
  description: string;
  lines: LedgerLine[];
};

const API_BASE = '/api/v1';
const TENANT_ID = localStorage.getItem('tenant_id') || '11111111-1111-1111-1111-111111111111';
const USER_ID = 'erp.operator';

const sanitizeNumber = (value: number) => (Number.isFinite(value) ? Number(value.toFixed(2)) : 0);

export const useAccounting = () => {
  const tokenRef = useRef<string | null>(null);

  const getToken = useCallback(async () => {
    if (tokenRef.current) {
      return tokenRef.current;
    }

    const response = await fetch(`${API_BASE}/auth/dev-token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tenant_id: TENANT_ID, user_id: USER_ID, role: 'ADMIN' }),
    });

    if (!response.ok) {
      throw new Error('Unable to generate dev token');
    }

    const payload = await response.json();
    tokenRef.current = payload.access_token;
    return tokenRef.current;
  }, []);

  const postEntry = useCallback(async (payload: PostEntryPayload) => {
    const token = await getToken();

    const entryDate = new Date(payload.date);
    const year = entryDate.getUTCFullYear();
    const month = entryDate.getUTCMonth() + 1;

    const response = await fetch(`${API_BASE}/ledger/journal`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        'X-Tenant-Id': TENANT_ID,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        tenant_id: TENANT_ID,
        year,
        month,
        entry_date: payload.date,
        description: payload.description,
        source_module: 'SALES',
        source_id: `sale:${Date.now()}`,
        currency: 'COP',
        lines: payload.lines.map((line) => ({
          account_code: line.account,
          account_name: `Cuenta ${line.account}`,
          debit: sanitizeNumber(line.debit),
          credit: sanitizeNumber(line.credit),
          cost_center: line.cost_center,
        })),
      }),
    });

    if (!response.ok) {
      throw new Error(await response.text());
    }

    return response.json();
  }, [getToken]);

  // Validacion de NIT con algoritmo oficial del digito de verificacion DIAN (Colombia).
  const validateNIT = useCallback(async (nit: string) => {
    const digits = nit.replace(/\D/g, '');
    if (digits.length < 6 || digits.length > 16) {
      return { valid: false, message: 'NIT invalido, debe incluir el digito de verificacion.' };
    }

    const body = digits.slice(0, -1);
    const dv = parseInt(digits.slice(-1), 10);
    const weights = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71];
    const reversed = body.split('').reverse().join('');
    let sum = 0;
    for (let i = 0; i < reversed.length && i < weights.length; i++) {
      sum += parseInt(reversed[i], 10) * weights[i];
    }
    const mod = sum % 11;
    const expectedDv = mod > 1 ? 11 - mod : mod;

    if (expectedDv === dv) {
      return { valid: true, message: 'NIT valido. Digito de verificacion DIAN correcto.' };
    }
    return { valid: false, message: 'Digito de verificacion invalido segun el algoritmo DIAN.' };
  }, []);

  return { postEntry, validateNIT };
};

