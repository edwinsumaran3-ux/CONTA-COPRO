import { useCallback, useEffect, useState } from 'react';

type LiveControls = {
  as_of: string;
  year: number;
  month: number | null;
  accounts: Array<{ account_code: string; account_name: string; debit: string; credit: string; net_debit: string }>;
  bank_accounts: Array<{ bank_code: string; account_number_last4: string; ledger_account_code: string; treasury_balance: string; ledger_period_movement: string }>;
  pending_warehouse_invoices: Array<{ receipt_id: string; receipt_number: string; supplier_name: string; receipt_date: string; accrual_amount: string }>;
  open_payables: Array<{ document_id: string; supplier_name: string; document: string; due_date: string | null; balance: string; support_status: string }>;
  pending_support_count: number;
  interpretation: { tax: string; banks: string; transitory: string };
};

const money = (value: string | number) => new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 }).format(Number(value) || 0);
const card: React.CSSProperties = { background: '#0b1b31', border: '1px solid #1e3a5f', borderRadius: 10, padding: 16, color: '#e6edf3' };

export default function LiveAccountingControls({ apiBase, token, tenantId, year }: { apiBase: string; token: string; tenantId: string; year: number }) {
  const [data, setData] = useState<LiveControls | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const refresh = useCallback(async () => {
    if (!token || !tenantId) return;
    setLoading(true); setError('');
    try {
      const response = await fetch(`${apiBase}/reports/live-accounting-controls?year=${year}`, {
        headers: { Authorization: `Bearer ${token}`, 'X-Tenant-Id': tenantId },
        cache: 'no-store',
      });
      if (!response.ok) throw new Error((await response.text()) || `HTTP ${response.status}`);
      setData(await response.json());
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'No se pudo consultar contabilidad.'); }
    finally { setLoading(false); }
  }, [apiBase, token, tenantId, year]);

  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => {
    const onVisible = () => { if (document.visibilityState === 'visible') void refresh(); };
    document.addEventListener('visibilitychange', onVisible);
    const interval = window.setInterval(() => { if (document.visibilityState === 'visible') void refresh(); }, 60_000);
    return () => { document.removeEventListener('visibilitychange', onVisible); window.clearInterval(interval); };
  }, [refresh]);

  return <div style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: 20, color: '#e6edf3', background: '#081629', fontFamily: "'Segoe UI',Arial,sans-serif" }}>
    <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16, marginBottom: 16 }}>
      <div><h2 style={{ margin: 0, color: '#58a6ff', fontSize: 18 }}>Control contable en vivo</h2><small style={{ color: '#8b949e' }}>PUC, IVA y retenciones, bancos, cuentas transitorias y soportes pendientes</small></div>
      <button type="button" onClick={() => void refresh()} disabled={loading} style={{ background: '#1769d2', color: 'white', border: 0, borderRadius: 6, padding: '9px 14px', cursor: 'pointer' }}>{loading ? 'Consultando…' : 'Actualizar ahora'}</button>
    </header>
    {error && <div role="alert" style={{ ...card, borderColor: '#f85149', color: '#ffb4ad', marginBottom: 14 }}>No se pudo cargar la consulta: {error}</div>}
    {data && <><p style={{ color: '#8b949e', fontSize: 11, margin: '0 0 14px' }}>Datos leídos del servidor: {new Date(data.as_of).toLocaleString('es-CO')}</p>
      <section style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(220px,1fr))', gap: 12, marginBottom: 18 }}>
        <article style={card}><strong>Remisiones con factura pendiente</strong><div style={{ fontSize: 24, marginTop: 8 }}>{data.pending_warehouse_invoices.length}</div><small>{money(data.pending_warehouse_invoices.reduce((sum, row) => sum + Number(row.accrual_amount), 0))} provisionado</small></article>
        <article style={card}><strong>Cuentas por pagar abiertas</strong><div style={{ fontSize: 24, marginTop: 8 }}>{data.open_payables.length}</div><small>{money(data.open_payables.reduce((sum, row) => sum + Number(row.balance), 0))} saldo abierto</small></article>
        <article style={card}><strong>Soportes por revisar</strong><div style={{ fontSize: 24, marginTop: 8 }}>{data.pending_support_count}</div><small>Sin asumir crédito de IVA</small></article>
        <article style={card}><strong>Cuentas bancarias</strong><div style={{ fontSize: 24, marginTop: 8 }}>{data.bank_accounts.length}</div><small>Saldos auxiliares y movimiento PUC</small></article>
      </section>
      <section style={{ ...card, marginBottom: 14 }}><h3 style={{ margin: '0 0 10px', fontSize: 14 }}>IVA, retenciones y cuentas transitorias</h3><p style={{ color: '#8b949e', fontSize: 12 }}>{data.interpretation.tax}</p><p style={{ color: '#8b949e', fontSize: 12 }}>{data.interpretation.transitory}</p><div style={{ overflowX: 'auto' }}><table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12 }}><thead><tr>{['Cuenta PUC','Descripción registrada','Débito','Crédito','Saldo neto'].map(x => <th key={x} style={{ textAlign: 'left', padding: 8, borderBottom: '1px solid #1e3a5f' }}>{x}</th>)}</tr></thead><tbody>{data.accounts.filter(a => a.account_code.startsWith('24') || a.account_code.startsWith('236') || a.account_code.startsWith('238')).map(a => <tr key={a.account_code}><td style={{ padding: 8 }}>{a.account_code}</td><td style={{ padding: 8 }}>{a.account_name}</td><td style={{ padding: 8 }}>{money(a.debit)}</td><td style={{ padding: 8 }}>{money(a.credit)}</td><td style={{ padding: 8 }}>{money(a.net_debit)}</td></tr>)}</tbody></table></div></section>
      <section style={{ ...card, marginBottom: 14 }}><h3 style={{ margin: '0 0 10px', fontSize: 14 }}>Tesorería y bancos</h3><p style={{ color: '#8b949e', fontSize: 12 }}>{data.interpretation.banks}</p><div style={{ overflowX: 'auto' }}><table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 12 }}><thead><tr>{['Banco','Cuenta','PUC','Saldo tesorería','Movimiento PUC del año'].map(x => <th key={x} style={{ textAlign: 'left', padding: 8, borderBottom: '1px solid #1e3a5f' }}>{x}</th>)}</tr></thead><tbody>{data.bank_accounts.map(b => <tr key={b.ledger_account_code}><td style={{ padding: 8 }}>{b.bank_code}</td><td style={{ padding: 8 }}>····{b.account_number_last4}</td><td style={{ padding: 8 }}>{b.ledger_account_code}</td><td style={{ padding: 8 }}>{money(b.treasury_balance)}</td><td style={{ padding: 8 }}>{money(b.ledger_period_movement)}</td></tr>)}</tbody></table></div></section>
      <section style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(320px,1fr))', gap: 14 }}>
        <article style={card}><h3 style={{ margin: '0 0 10px', fontSize: 14 }}>Recepciones esperando factura</h3>{data.pending_warehouse_invoices.map(r => <p key={r.receipt_id} style={{ borderBottom: '1px solid #1e3a5f', paddingBottom: 8, fontSize: 12 }}>{r.receipt_number} · {r.supplier_name} · {money(r.accrual_amount)}</p>)}{!data.pending_warehouse_invoices.length && <small>Sin recepciones pendientes.</small>}</article>
        <article style={card}><h3 style={{ margin: '0 0 10px', fontSize: 14 }}>Cuentas por pagar y soportes</h3>{data.open_payables.map(d => <p key={d.document_id} style={{ borderBottom: '1px solid #1e3a5f', paddingBottom: 8, fontSize: 12 }}>{d.document} · {d.supplier_name} · {money(d.balance)} · {d.support_status}{d.due_date ? ` · vence ${d.due_date}` : ''}</p>)}{!data.open_payables.length && <small>Sin saldos pendientes.</small>}</article>
      </section>
    </>}
    {!data && !loading && !error && <div style={card}>No hay respuesta de consulta.</div>}
  </div>;
}
