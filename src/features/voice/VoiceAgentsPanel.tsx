import React, { useEffect, useMemo, useRef, useState } from 'react';

/**
 * CONTA-COPRO AI — Agente conversacional de VOZ REAL (no solo lectura de reportes).
 *
 * Flujo completo por mensaje:
 *   🎤 Voz (Web Speech API es-CO o grabación -> /agents/transcribe con Gemini/Whisper)
 *     -> texto
 *     -> POST /agents/chat  (backend RAZONA en bucle ReAct):
 *          Memoria persistente (Postgres)
 *          LLM Gemini / Claude / Ollama decide herramientas SQL seguras
 *          Observaciones -> más consultas -> respuesta final explicada
 *     -> respuesta hablada con acento colombiano (TTS es-CO)
 *
 * Ejemplo: "¿Por qué bajó la utilidad este mes?" -> el agente consulta ventas,
 * gastos, compras y nómina, compara períodos y EXPLICA la causa, no lee un guion.
 */

type VoiceAgentsPanelProps = {
  apiBase?: string;
  token?: string;
  tenantId?: string;
};

const DEFAULT_TENANT_ID = '11111111-1111-1111-1111-111111111111';
const DEV_USER_ID = '22222222-2222-2222-2222-222222222222';
const SESSION_STORAGE_KEY = 'contapro_ai_session';

/* ------------------------------------------------------------------ */
/* Tipos                                                               */
/* ------------------------------------------------------------------ */
type ReasoningStep = {
  iteration: number;
  thought: string;
  action: { tool: string; params?: Record<string, unknown> } | null;
  observation?: string | null;
  final?: boolean;
};

type ChatMessage = {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  steps?: ReasoningStep[];
  provider?: string;
  fallback?: boolean;
};

/* ------------------------------------------------------------------ */
/* Voz colombiana (TTS es-CO)                                          */
/* ------------------------------------------------------------------ */
export const speakColombiano = (text: string) => {
  if (typeof window === 'undefined' || !window.speechSynthesis) return;
  const synth = window.speechSynthesis;
  const doSpeak = () => {
    const voices = synth.getVoices();
    // Prioridad: acento colombiano -> latino -> cualquier español
    const voice =
      voices.find((v) => v.lang === 'es-CO') ||
      voices.find((v) => v.lang.startsWith('es-CO')) ||
      voices.find((v) => v.lang === 'es-419') ||
      voices.find((v) => v.lang === 'es-MX') ||
      voices.find((v) => v.lang === 'es-US') ||
      voices.find((v) => v.lang.startsWith('es'));
    synth.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    if (voice) utter.voice = voice;
    utter.lang = voice?.lang || 'es-CO';
    utter.rate = 0.96;
    utter.pitch = 1;
    utter.volume = 0.9;
    synth.speak(utter);
  };
  if (synth.getVoices().length > 0) {
    doSpeak();
  } else {
    synth.onvoiceschanged = () => {
      synth.onvoiceschanged = null;
      doSpeak();
    };
  }
};

const saludoConFechaHora = (): string => {
  const ahora = new Date();
  const fecha = new Intl.DateTimeFormat('es-CO', {
    timeZone: 'America/Bogota',
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(ahora);
  const hora = new Intl.DateTimeFormat('es-CO', {
    timeZone: 'America/Bogota',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  }).format(ahora);
  const horaBogota = Number(
    new Intl.DateTimeFormat('en-US', { timeZone: 'America/Bogota', hour: 'numeric', hour12: false }).format(ahora),
  );
  const saludo =
    horaBogota >= 5 && horaBogota < 12
      ? 'Buenos días'
      : horaBogota >= 12 && horaBogota < 19
        ? 'Buenas tardes'
        : 'Buenas noches';
  return `${saludo}. Hoy es ${fecha}, son las ${hora}, hora de Colombia.`;
};

/* ------------------------------------------------------------------ */
/* Cliente API con dev-token (mismo patrón del resto del sistema)      */
/* ------------------------------------------------------------------ */
const makeApiClient = (apiBase: string, externalToken: string, tenantId: string) => {
  let runtimeToken = '';
  const requestDevToken = async (): Promise<string> => {
    const response = await fetch(`${apiBase}/auth/dev-token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tenant_id: tenantId, user_id: DEV_USER_ID, role: 'ADMIN' }),
    });
    if (!response.ok) throw new Error(await response.text());
    const payload = await response.json();
    runtimeToken = String(payload.access_token || '');
    return runtimeToken;
  };
  const ensureToken = async (): Promise<string> => {
    if (externalToken) return externalToken;
    if (runtimeToken) return runtimeToken;
    return requestDevToken();
  };
  const getJson = async (path: string): Promise<unknown> => {
    const bearerToken = await ensureToken();
    const response = await fetch(`${apiBase}${path}`, {
      headers: { Authorization: `Bearer ${bearerToken}`, 'X-Tenant-Id': tenantId },
    });
    if (!response.ok) throw new Error(await response.text());
    return response.json();
  };
  return { getJson, ensureToken };
};

/* ------------------------------------------------------------------ */
/* Sesión de memoria conversacional                                    */
/* ------------------------------------------------------------------ */
const obtenerSessionId = (): string => {
  try {
    let sid = localStorage.getItem(SESSION_STORAGE_KEY);
    if (!sid) {
      sid =
        typeof crypto !== 'undefined' && 'randomUUID' in crypto
          ? crypto.randomUUID()
          : `sesion-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
      localStorage.setItem(SESSION_STORAGE_KEY, sid);
    }
    return sid;
  } catch {
    return 'default';
  }
};

/* ------------------------------------------------------------------ */
/* Agentes rápidos (preguntas canónicas enviadas al razonador)         */
/* ------------------------------------------------------------------ */
const AGENTES_RAPIDOS: { id: string; nombre: string; emoji: string; color: string; pregunta: string }[] = [
  {
    id: 'maestro',
    nombre: 'Informe Maestro',
    emoji: '🧠',
    color: '#8957e5',
    pregunta: 'Genera el informe general ejecutivo del sistema en tiempo real',
  },
  {
    id: 'utilidad',
    nombre: 'Análisis de Utilidad',
    emoji: '📉',
    color: '#f85149',
    pregunta: '¿Por qué bajó la utilidad este mes? Analiza ventas, costos, gastos y nómina comparando con el mes anterior y explícame la causa principal.',
  },
  {
    id: 'inventarios',
    nombre: 'Inventarios',
    emoji: '📦',
    color: '#a371f7',
    pregunta: '¿Cómo están los movimientos e informes de inventario en tiempo real? ¿Hay productos bajo el mínimo?',
  },
  {
    id: 'nomina',
    nombre: 'Nómina',
    emoji: '👥',
    color: '#3fb950',
    pregunta: 'Explícame detalladamente cómo está la nómina del período actual con su costo laboral completo.',
  },
  {
    id: 'financiero',
    nombre: 'Financiero y DIAN',
    emoji: '📊',
    color: '#d29922',
    pregunta: 'Dame el estado financiero actual, indicadores de liquidez y endeudamiento, y las obligaciones normativas DIAN vigentes.',
  },
];

/* ------------------------------------------------------------------ */
/* Panel conversacional                                                */
/* ------------------------------------------------------------------ */
export const VoiceAgentsPanel: React.FC<VoiceAgentsPanelProps> = ({
  apiBase = '/api/v1',
  token = '',
  tenantId = '',
}) => {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [isBusy, setIsBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [recording, setRecording] = useState(false);
  const [notice, setNotice] = useState('');

  const effectiveTenantId = tenantId || localStorage.getItem('tenant_id') || DEFAULT_TENANT_ID;
  const client = useMemo(() => makeApiClient(apiBase, token, effectiveTenantId), [apiBase, token, effectiveTenantId]);
  const sessionId = useMemo(obtenerSessionId, []);

  const recognitionRef = useRef<any>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const sendRef = useRef<(text: string) => Promise<void>>(async () => {});

  /* --- Bienvenida hablada al abrir el panel --- */
  useEffect(() => {
    if (open && messages.length === 0) {
      const bienvenida =
        `${saludoConFechaHora()} Soy CONTA-COPRO AI, tu contador público colombiano con especialización en derecho tributario. ` +
        'Ya no solo leo reportes: razono sobre tus datos. Pregúntame por ejemplo: ¿por qué bajó la utilidad este mes?';
      setMessages([{ id: `bienvenida-${Date.now()}`, role: 'assistant', content: bienvenida }]);
      speakColombiano(bienvenida);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  /* --- Auto-scroll del chat --- */
  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages, isBusy]);

  useEffect(() => {
    if (!open) {
      window.speechSynthesis?.cancel();
      detenerEscucha();
      detenerGrabacion();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  /* --- Enviar pregunta al agente que RAZONA en el backend --- */
  const enviarMensaje = async (raw: string): Promise<void> => {
    const texto = raw.trim();
    if (!texto || isBusy) return;
    window.speechSynthesis?.cancel();
    setNotice('');
    setInput('');
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: 'user', content: texto }]);
    setIsBusy(true);
    try {
      const bearerToken = await client.ensureToken();
      const response = await fetch(`${apiBase}/agents/chat`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${bearerToken}`,
          'X-Tenant-Id': effectiveTenantId,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ question: texto, session_id: sessionId }),
      });
      if (!response.ok) throw new Error(await response.text());
      const data = await response.json();
      const respuesta = String(data.answer ?? 'No obtuve una respuesta clara, intenta de nuevo.');
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          content: respuesta,
          steps: Array.isArray(data.reasoning_steps) ? data.reasoning_steps : undefined,
          provider: typeof data.provider === 'string' ? data.provider : undefined,
          fallback: Boolean(data.fallback),
        },
      ]);
      if (data.notice) setNotice(String(data.notice));
      speakColombiano(respuesta);
    } catch {
      const error =
        'Tuve un problema de conexión al razonar esa pregunta. Verifica que el servidor esté activo e inténtalo nuevamente.';
      setMessages((prev) => [...prev, { id: `e-${Date.now()}`, role: 'assistant', content: error }]);
      speakColombiano(error);
    } finally {
      setIsBusy(false);
    }
  };
  sendRef.current = enviarMensaje;

  /* --- Voz -> texto: Web Speech API (Chrome/Edge) es-CO --- */
  const iniciarEscucha = () => {
    window.speechSynthesis?.cancel();
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      void iniciarGrabacion(); // Fallback: grabar y transcribir en el backend
      return;
    }
    try {
      const reconocimiento = new SR();
      let textoFinal = '';
      reconocimiento.lang = 'es-CO';
      reconocimiento.interimResults = true;
      reconocimiento.continuous = false;
      reconocimiento.maxAlternatives = 1;
      reconocimiento.onresult = (evento: any) => {
        let intermedio = '';
        for (let i = evento.resultIndex; i < evento.results.length; i++) {
          const resultado = evento.results[i];
          if (resultado.isFinal) textoFinal += resultado[0].transcript;
          else intermedio += resultado[0].transcript;
        }
        setInput((textoFinal + intermedio).trim());
      };
      reconocimiento.onerror = () => {
        setListening(false);
        setNotice('No pude escucharte bien. Acércate al micrófono e intenta otra vez.');
      };
      reconocimiento.onend = () => {
        setListening(false);
        const texto = textoFinal.trim();
        if (texto) void sendRef.current(texto);
      };
      recognitionRef.current = reconocimiento;
      setListening(true);
      reconocimiento.start();
    } catch {
      setListening(false);
      void iniciarGrabacion();
    }
  };

  const detenerEscucha = () => {
    try {
      recognitionRef.current?.stop();
    } catch { /* silencioso */ }
    recognitionRef.current = null;
    setListening(false);
  };

  /* --- Voz -> texto fallback: grabar audio y transcribir en backend --- */
  const iniciarGrabacion = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const grabadora = new MediaRecorder(stream);
      audioChunksRef.current = [];
      grabadora.ondataavailable = (evento) => {
        if (evento.data.size > 0) audioChunksRef.current.push(evento.data);
      };
      grabadora.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        const blob = new Blob(audioChunksRef.current, { type: grabadora.mimeType || 'audio/webm' });
        if (blob.size < 1200) {
          setNotice('La grabación quedó muy corta; mantén presionado y habla con claridad.');
          return;
        }
        setIsBusy(true);
        try {
          const bearerToken = await client.ensureToken();
          const formulario = new FormData();
          formulario.append('file', blob, 'voz.webm');
          const response = await fetch(`${apiBase}/agents/transcribe`, {
            method: 'POST',
            headers: { Authorization: `Bearer ${bearerToken}`, 'X-Tenant-Id': effectiveTenantId },
            body: formulario,
          });
          const data = await response.json();
          const texto = String(data.text ?? '').trim();
          if (data.status === 'ok' && texto) {
            void sendRef.current(texto);
          } else {
            setNotice(String(data.message ?? 'No logré transcribir el audio.'));
          }
        } catch {
          setNotice('No pude transcribir la grabación en este momento.');
        } finally {
          setIsBusy(false);
        }
      };
      recorderRef.current = grabadora;
      setRecording(true);
      grabadora.start();
    } catch {
      setNotice('No hay acceso al micrófono. Revisa los permisos del navegador.');
    }
  };

  const detenerGrabacion = () => {
    try {
      recorderRef.current?.stop();
    } catch { /* silencioso */ }
    recorderRef.current = null;
    setRecording(false);
  };

  const alternarMicrofono = () => {
    if (listening) detenerEscucha();
    else if (recording) detenerGrabacion();
    else iniciarEscucha();
  };

  const borrarMemoria = async () => {
    try {
      const bearerToken = await client.ensureToken();
      await fetch(`${apiBase}/agents/chat/${encodeURIComponent(sessionId)}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${bearerToken}`, 'X-Tenant-Id': effectiveTenantId },
      });
    } catch { /* silencioso */ }
    window.speechSynthesis?.cancel();
    setMessages([]);
    setNotice('Memoria borrada. Empezamos una conversación nueva.');
  };

  const capturaActiva = listening || recording;

  return (
    <>
      {/* Lanzador flotante */}
      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          title="CONTA-COPRO AI — Agente contable que razona"
          style={{
            position: 'fixed', right: 22, bottom: 22, zIndex: 1200,
            width: 58, height: 58, borderRadius: '50%', border: 'none', cursor: 'pointer',
            background: 'linear-gradient(135deg, #1f6feb, #a371f7)',
            boxShadow: '0 8px 24px rgba(31,111,235,0.45)',
            display: 'grid', placeItems: 'center', fontSize: 26,
          }}
        >
          🎙️
        </button>
      )}

      {/* Panel principal */}
      {open && (
        <div style={{
          position: 'fixed', right: 22, bottom: 22, zIndex: 1200,
          width: 440, maxHeight: '82vh', display: 'flex', flexDirection: 'column',
          background: '#0d1117', border: '1px solid #30363d', borderRadius: 14,
          boxShadow: '0 16px 48px rgba(0,0,0,0.55)', padding: 14, color: '#e6edf3',
        }}>
          {/* Encabezado */}
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
            <div>
              <strong style={{ fontSize: 15 }}>🧠 CONTA-COPRO AI</strong>
              <div style={{ fontSize: 11, color: '#8b949e' }}>
                Contador + abogado tributario · razona tus datos · memoria activa
              </div>
            </div>
            <div style={{ display: 'flex', gap: 6 }}>
              <button
                type="button"
                onClick={() => void borrarMemoria()}
                title="Borrar memoria de la conversación"
                style={{ width: 30, height: 30, borderRadius: '50%', border: 'none', cursor: 'pointer', background: '#21262d', color: '#e6edf3' }}
              >
                🧹
              </button>
              <button
                type="button"
                onClick={() => { window.speechSynthesis?.cancel(); setOpen(false); }}
                title="Cerrar"
                style={{ width: 30, height: 30, borderRadius: '50%', border: 'none', cursor: 'pointer', background: '#21262d', color: '#e6edf3' }}
              >
                ✕
              </button>
            </div>
          </div>

          {/* Agentes rápidos */}
          <div style={{ display: 'flex', gap: 6, overflowX: 'auto', paddingBottom: 6, marginBottom: 6, borderBottom: '1px solid #21262d' }}>
            {AGENTES_RAPIDOS.map((agente) => (
              <button
                key={agente.id}
                type="button"
                disabled={isBusy}
                onClick={() => void enviarMensaje(agente.pregunta)}
                title={agente.pregunta}
                style={{
                  flexShrink: 0, padding: '5px 9px', borderRadius: 999, cursor: isBusy ? 'wait' : 'pointer',
                  border: `1px solid ${agente.color}66`, background: `${agente.color}18`, color: '#e6edf3', fontSize: 11,
                }}
              >
                {agente.emoji} {agente.nombre}
              </button>
            ))}
          </div>

          {/* Conversación */}
          <div ref={scrollRef} style={{ flex: 1, minHeight: 220, maxHeight: '48vh', overflowY: 'auto', display: 'grid', gap: 10, paddingRight: 4 }}>
            {messages.map((mensaje) => (
              <div key={mensaje.id} style={{ display: 'flex', justifyContent: mensaje.role === 'user' ? 'flex-end' : 'flex-start' }}>
                <div style={{
                  maxWidth: '92%', padding: '9px 12px', borderRadius: 12, whiteSpace: 'pre-wrap',
                  background: mensaje.role === 'user' ? '#1f6feb33' : '#161b22',
                  border: `1px solid ${mensaje.role === 'user' ? '#1f6feb88' : '#30363d'}`,
                  fontSize: 12.5, lineHeight: 1.55, textAlign: 'left',
                }}>
                  {mensaje.role === 'assistant' && (
                    <div style={{ fontSize: 10.5, color: '#8b949e', marginBottom: 4 }}>
                      🧠 CONTA-COPRO AI{mensaje.provider ? ` · ${mensaje.provider}` : ''}{mensaje.fallback ? ' · modo determinista' : ''}
                    </div>
                  )}
                  {mensaje.content}

                  {/* Pasos de razonamiento ReAct */}
                  {mensaje.steps && mensaje.steps.length > 0 && (
                    <details style={{ marginTop: 8, fontSize: 11, color: '#8b949e' }}>
                      <summary style={{ cursor: 'pointer', color: '#58a6ff' }}>
                        🔍 Ver razonamiento ({mensaje.steps.length} paso{mensaje.steps.length > 1 ? 's' : ''})
                      </summary>
                      <div style={{ marginTop: 6, display: 'grid', gap: 6 }}>
                        {mensaje.steps.map((paso) => (
                          <div key={`${mensaje.id}-paso-${paso.iteration}`} style={{
                            borderLeft: '2px solid #30363d', paddingLeft: 8,
                          }}>
                            <strong style={{ color: '#c9d1d9' }}>Paso {paso.iteration}</strong>
                            {paso.thought && <div>💭 {paso.thought}</div>}
                            {paso.action && (
                              <div>
                                🔧 {paso.action.tool}
                                {paso.action.params?.sql ? (
                                  <code style={{ display: 'block', color: '#7ee787', wordBreak: 'break-all', marginTop: 2 }}>
                                    {String(paso.action.params.sql).slice(0, 220)}
                                  </code>
                                ) : null}
                                {paso.action.params?.table ? ` (${String(paso.action.params.table)})` : ''}
                              </div>
                            )}
                            {paso.observation && (
                              <div style={{ color: '#8b949e', wordBreak: 'break-word' }}>👁️ {paso.observation.slice(0, 300)}</div>
                            )}
                          </div>
                        ))}
                      </div>
                    </details>
                  )}

                  {mensaje.role === 'assistant' && (
                    <div style={{ marginTop: 8, display: 'flex', gap: 6 }}>
                      <button
                        type="button"
                        onClick={() => speakColombiano(mensaje.content)}
                        className="btn-fluent-primary"
                        style={{ padding: '4px 9px', fontSize: 11 }}
                      >
                        🔁 Repetir
                      </button>
                      <button
                        type="button"
                        onClick={() => window.speechSynthesis?.cancel()}
                        style={{ padding: '4px 9px', fontSize: 11, borderRadius: 6, border: '1px solid #30363d', background: '#21262d', color: '#e6edf3', cursor: 'pointer' }}
                      >
                        ⏹ Silenciar
                      </button>
                    </div>
                  )}
                </div>
              </div>
            ))}

            {isBusy && (
              <div style={{ display: 'flex', justifyContent: 'flex-start' }}>
                <div style={{
                  padding: '9px 12px', borderRadius: 12, background: '#161b22', border: '1px solid #30363d',
                  fontSize: 12, color: '#8b949e',
                }}>
                  🧠 Razonando: consultando ventas, costos, gastos y nómina...
                </div>
              </div>
            )}
          </div>

          {notice && (
            <div style={{ marginTop: 6, fontSize: 11, color: '#d29922', background: '#d2992218', border: '1px solid #d2992255', borderRadius: 8, padding: '6px 9px' }}>
              ⚠️ {notice}
            </div>
          )}

          {/* Barra de entrada */}
          <form
            onSubmit={(evento) => { evento.preventDefault(); void enviarMensaje(input); }}
            style={{ display: 'flex', gap: 8, marginTop: 8 }}
          >
            <button
              type="button"
              onClick={alternarMicrofono}
              disabled={isBusy}
              title={listening ? 'Escuchando... habla ahora' : recording ? 'Grabando... pulsa para enviar' : 'Hablar con el agente'}
              style={{
                width: 42, height: 42, borderRadius: '50%', border: 'none', cursor: 'pointer', flexShrink: 0,
                background: capturaActiva ? 'linear-gradient(135deg,#f85149,#d29922)' : 'linear-gradient(135deg,#1f6feb,#a371f7)',
                boxShadow: capturaActiva ? '0 0 0 4px rgba(248,81,73,0.25)' : 'none',
                animation: capturaActiva ? 'pulse 1.2s ease-in-out infinite' : 'none',
                fontSize: 17, color: '#fff',
              }}
            >
              {listening ? '👂' : recording ? '⏹' : '🎤'}
            </button>
            <input
              value={input}
              onChange={(evento) => setInput(evento.target.value)}
              placeholder={capturaActiva ? 'Escuchándote...' : 'Pregunta: ¿por qué bajó la utilidad este mes?'}
              disabled={isBusy || capturaActiva}
              style={{
                flex: 1, padding: '9px 12px', borderRadius: 10, fontSize: 12.5,
                background: '#010409', border: '1px solid #30363d', color: '#e6edf3', outline: 'none',
              }}
            />
            <button
              type="submit"
              disabled={isBusy || !input.trim()}
              className="btn-fluent-primary"
              style={{ padding: '9px 14px', fontSize: 12.5, opacity: !input.trim() && !isBusy ? 0.5 : 1 }}
            >
              Enviar ➤
            </button>
          </form>
          <div style={{ fontSize: 10, color: '#8b949e', marginTop: 5, textAlign: 'center' }}>
            Habla o escribe · el agente consulta la base de datos real y explica sus conclusiones
          </div>
        </div>
      )}

      {/* Animación de pulso para el micrófono */}
      <style>{`
        @keyframes pulse {
          0% { transform: scale(1); }
          50% { transform: scale(1.08); }
          100% { transform: scale(1); }
        }
      `}</style>
    </>
  );
};

export default VoiceAgentsPanel;