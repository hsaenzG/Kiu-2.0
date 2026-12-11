import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, askKiu } from "./api";
import { Markdown } from "./Markdown";

interface Msg {
  role: "user" | "kiu" | "error";
  text: string;
}

const SUGGESTIONS = [
  "Compara Lambda en AWS, Google Cloud y Azure",
  "¿Qué es Cloud Run en Google Cloud?",
  "Revisa mi plan: bucket público con acceso 0.0.0.0/0",
  "¿Qué fuentes usas?",
];

export function Chat({ onExpired }: { onExpired: () => void }) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [sessionId] = useState(() => crypto.randomUUID());
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  const send = async (raw: string) => {
    const text = raw.trim();
    if (!text || busy) return;
    setMessages((m) => [...m, { role: "user", text }]);
    setInput("");
    setBusy(true);
    try {
      const answer = await askKiu(text, sessionId);
      setMessages((m) => [...m, { role: "kiu", text: answer }]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return onExpired();
      setMessages((m) => [...m, { role: "error", text: (err as Error).message }]);
    } finally {
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void send(input);
  };

  return (
    <section className="chat" aria-label="Conversación con Kiu">
      <div className="messages" aria-live="polite">
        {messages.length === 0 && (
          <div className="welcome">
            <img
              src="/assets/brand/kiu-avatar-192.webp"
              alt="Kiu, un quetzal curioso con tres nodos conectados"
              width="96"
              height="96"
            />
            <h2>¡Hola! Soy Kiu</h2>
            <p>
              Soy tu guía para entender la nube. Pregúntame por un servicio, compáralo entre proveedores o
              pídeme revisar un plan de infraestructura.
            </p>
            <div className="chips">
              {SUGGESTIONS.map((s) => (
                <button key={s} className="chip" onClick={() => void send(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.role === "kiu" && <img
                className="avatar"
                src="/assets/brand/kiu-avatar-compact-72.webp"
                srcSet="/assets/brand/kiu-avatar-compact-72.webp 1x, /assets/brand/kiu-avatar-compact-144.webp 2x"
                alt=""
                width="36"
                height="36"
              />}
            <div className="bubble">{m.role === "kiu" ? <Markdown text={m.text} /> : <p>{m.text}</p>}</div>
          </div>
        ))}

        {busy && (
          <div className="msg kiu">
            <img
                className="avatar"
                src="/assets/brand/kiu-avatar-compact-72.webp"
                srcSet="/assets/brand/kiu-avatar-compact-72.webp 1x, /assets/brand/kiu-avatar-compact-144.webp 2x"
                alt=""
                width="36"
                height="36"
              />
            <div className="bubble typing" aria-label="Kiu está escribiendo">
              <span />
              <span />
              <span />
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form className="composer" onSubmit={submit}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Pregúntale algo a Kiu…"
          maxLength={512}
          aria-label="Tu pregunta"
          disabled={busy}
        />
        <button
          data-component="button"
          data-variant="primary"
          data-round="full"
          data-size="medium"
          type="submit"
          disabled={busy || !input.trim()}
        >
          Enviar
        </button>
      </form>
      <p className="disclaimer">
        Kiu es una guía educativa. Verifica siempre en la documentación oficial antes de llevar algo a producción.
      </p>
    </section>
  );
}
