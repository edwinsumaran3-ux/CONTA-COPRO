/**
 * ApiConfigPanel — Estado de integraciones administradas por el servidor.
 */
import React, { useEffect, useState } from 'react';

const C = {
  bg: '#020812', bgCard: '#080f1f', bgRow: '#0b1525',
  border: '#1a3050', text: '#e2eaf8', muted: '#6e93b8',
  dim: '#3d6080', accent: '#38bdf8', blue: '#0078d4',
  green: '#22c55e', yellow: '#f59e0b', red: '#ef4444', purple: '#a855f7',
};

const Section = ({ title, icon, color, children }: { title: string; icon: string; color: string; children: React.ReactNode }) => (
  <div style={{ background: C.bgCard, border: `1px solid ${color}33`, borderTop: `3px solid ${color}`, borderRadius: 12, padding: '18px 20px' }}>
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
      <span style={{ fontSize: 20 }}>{icon}</span>
      <h3 style={{ margin: 0, fontSize: 14, fontWeight: 800, color: C.text }}>{title}</h3>
    </div>
    {children}
  </div>
);

export const ApiConfigPanel: React.FC = () => {
  const [geminiConfigured, setGeminiConfigured] = useState<boolean | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch('/api/v1/ai/config/status')
      .then(response => response.ok ? response.json() : Promise.reject(new Error('No disponible')))
      .then(data => { if (!cancelled) setGeminiConfigured(Boolean(data.gemini_configured)); })
      .catch(() => { if (!cancelled) setGeminiConfigured(null); });
    return () => { cancelled = true; };
  }, []);

  return (
    <div style={{ height: '100%', overflowY: 'auto', background: C.bg, color: C.text, fontFamily: "'Segoe UI', Arial, sans-serif", padding: '18px 20px' }}>

      {/* Header */}
      <div style={{ marginBottom: 20 }}>
        <h1 style={{ margin: '0 0 4px', fontSize: 17, fontWeight: 900, color: C.text }}>⚙️ Estado de integraciones</h1>
        <p style={{ margin: 0, fontSize: 12, color: C.muted }}>
          Las credenciales de IA se administran en el backend y no se guardan en este navegador.
        </p>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>

        {/* ─── GEMINI ─── */}
        <Section title="Google Gemini API — IA para leer facturas" icon="🤖" color={C.blue}>
          <p style={{ margin: '0 0 14px', fontSize: 12, color: C.muted, lineHeight: 1.6 }}>
            El backend usa la clave administrada por el propietario del servicio Railway para procesar solicitudes de IA.
          </p>
          <div style={{ color: geminiConfigured === true ? C.green : geminiConfigured === false ? C.yellow : C.muted, fontSize: 12, fontWeight: 700 }}>
            {geminiConfigured === true ? '✓ Gemini configurado en el backend.' : geminiConfigured === false ? 'Gemini todavía no está configurado en Railway.' : 'No se pudo consultar el estado del backend.'}
          </div>
          <p style={{ margin: '8px 0 0', color: C.dim, fontSize: 11 }}>
            El administrador puede configurar GEMINI_API_KEY y GEMINI_MODEL en Variables del servicio backend.
          </p>
        </Section>

        {/* ─── AUDIO DE VOZ ─── */}
        <Section title="Audio de voz — Web Speech API" icon="🔊" color={C.green}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <div>
              <p style={{ margin: '0 0 10px', fontSize: 12, color: C.muted, lineHeight: 1.6 }}>
                El audio de bienvenida y las explicaciones de planes usan la <strong style={{ color: C.green }}>Web Speech API del navegador</strong>.
                Es completamente gratuita, no necesita clave API y funciona con las voces de Google instaladas en tu dispositivo.
              </p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {[
                  { icon: '✓', text: '100% gratis, sin límites', color: C.green },
                  { icon: '✓', text: 'Sin API key ni cuenta Google', color: C.green },
                  { icon: '✓', text: 'Funciona offline (voz del sistema)', color: C.green },
                  { icon: '✓', text: 'Voz Google disponible en Chrome/Edge', color: C.green },
                ].map((i, j) => (
                  <div key={j} style={{ display: 'flex', gap: 8, fontSize: 12, color: C.muted }}>
                    <span style={{ color: i.color, fontWeight: 700 }}>{i.icon}</span> {i.text}
                  </div>
                ))}
              </div>
            </div>
            <div style={{ background: C.bgRow, borderRadius: 10, padding: '14px 16px' }}>
              <p style={{ margin: '0 0 10px', fontSize: 12, fontWeight: 700, color: C.text }}>🎯 Probar audio ahora</p>
              <p style={{ margin: '0 0 10px', fontSize: 11, color: C.dim }}>Haz clic para escuchar la voz que usará el sistema contigo.</p>
              <button type="button" onClick={() => {
                const synth = window.speechSynthesis;
                if (!synth) return;
                synth.cancel();
                const voices = synth.getVoices();
                const voice = voices.find(v => v.lang.startsWith('es') && /google/i.test(v.name)) || voices.find(v => v.lang.startsWith('es'));
                const u = new SpeechSynthesisUtterance('Hola, esta es tu voz de CONTA PRO. El audio funciona correctamente en tu dispositivo.');
                if (voice) u.voice = voice;
                u.lang = 'es-CO'; u.rate = 0.91; u.pitch = 0.88;
                synth.speak(u);
              }} style={{
                width: '100%', padding: '9px', background: `${C.green}18`,
                border: `1px solid ${C.green}44`, borderRadius: 8,
                color: C.green, fontWeight: 700, fontSize: 12, cursor: 'pointer',
                fontFamily: "'Segoe UI', Arial, sans-serif",
              }}>
                🔊 Probar voz
              </button>
              <button type="button" onClick={() => window.speechSynthesis?.cancel()} style={{
                width: '100%', marginTop: 6, padding: '7px',
                background: `${C.red}12`, border: `1px solid ${C.red}33`,
                borderRadius: 8, color: C.red, fontWeight: 700, fontSize: 11, cursor: 'pointer',
                fontFamily: "'Segoe UI', Arial, sans-serif",
              }}>
                ⏹ Detener audio
              </button>
            </div>
          </div>
        </Section>

        {/* ─── ESTADO ACTUAL ─── */}
        <Section title="Estado de tu configuración" icon="📊" color={C.accent}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 10 }}>
            {[
              {
                label: 'Gemini IA (facturas)',
                status: geminiConfigured === true ? 'CONFIGURADO' : geminiConfigured === false ? 'SIN CONFIGURAR' : 'NO DISPONIBLE',
                color: geminiConfigured === true ? C.green : geminiConfigured === false ? C.yellow : C.red,
                desc: 'Estado reportado por el backend Railway.',
              },
              {
                label: 'Audio de voz',
                status: 'speechSynthesis' in window ? 'ACTIVO' : 'NO DISPONIBLE',
                color: 'speechSynthesis' in window ? C.green : C.red,
                desc: 'speechSynthesis' in window ? 'Web Speech API disponible en tu navegador.' : 'Tu navegador no soporta audio de voz.',
              },
            ].map((s, i) => (
              <div key={i} style={{ background: C.bgRow, borderRadius: 10, padding: '12px 14px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                  <span style={{ fontSize: 12, color: C.text, fontWeight: 700 }}>{s.label}</span>
                  <span style={{ background: `${s.color}22`, color: s.color, border: `1px solid ${s.color}44`, padding: '2px 10px', borderRadius: 20, fontSize: 10, fontWeight: 800 }}>{s.status}</span>
                </div>
                <p style={{ margin: 0, fontSize: 11, color: C.dim }}>{s.desc}</p>
              </div>
            ))}
          </div>
        </Section>

      </div>
    </div>
  );
};

export default ApiConfigPanel;

