import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, askKiuStream } from "./api";
import { McpConnect } from "./components/McpConnect";
import { Markdown } from "./Markdown";
import { visibleText } from "./sse";

interface Msg {
  id: number;
  role: "user" | "kiu" | "error";
  /** Texto crudo tal como llega del servidor; se filtra con visibleText al renderizar. */
  text: string;
  streaming?: boolean;
}

const TOOL_LABELS: Record<string, string> = {
  kiu_web_search: "Buscando en la web…",
  kiu_docs_search: "Consultando la documentación oficial…",
  kiu_docs_read: "Leyendo la documentación…",
};
const toolLabel = (name: string) => TOOL_LABELS[name] ?? "Consultando herramientas…";

const AVATAR = (
  <img
    className="avatar"
    src="/assets/brand/kiu-avatar-compact-72.webp"
    srcSet="/assets/brand/kiu-avatar-compact-72.webp 1x, /assets/brand/kiu-avatar-compact-144.webp 2x"
    alt=""
    width="36"
    height="36"
  />
);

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
  const [tool, setTool] = useState<string | null>(null);
  const [sessionId] = useState(() => crypto.randomUUID());
  const endRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const stickRef = useRef(true);
  const abortRef = useRef<AbortController | null>(null);
  const nextId = useRef(1);

  // Sigue el final solo si el usuario no se alejo hacia arriba para leer.
  useEffect(() => {
    if (stickRef.current) endRef.current?.scrollIntoView({ behavior: "auto", block: "end" });
  }, [messages, tool]);

  useEffect(() => () => abortRef.current?.abort(), []);

  const onScroll = () => {
    const el = listRef.current;
    if (el) stickRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  const patch = (id: number, fn: (m: Msg) => Msg) =>
    setMessages((all) => all.map((m) => (m.id === id ? fn(m) : m)));

  const send = async (raw: string) => {
    const text = raw.trim();
    if (!text || busy) return;
    const kiuId = nextId.current + 1;
    setMessages((m) => [
      ...m,
      { id: nextId.current, role: "user", text },
      { id: kiuId, role: "kiu", text: "", streaming: true },
    ]);
    nextId.current += 2;
    setInput("");
    setBusy(true);
    setTool(null);
    stickRef.current = true;
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await askKiuStream(
        text,
        sessionId,
        {
          onDelta: (chunk) => {
            setTool(null);
            patch(kiuId, (m) => ({ ...m, text: m.text + chunk }));
          },
          onTool: (name) => setTool(name),
        },
        controller.signal,
      );
      patch(kiuId, (m) => ({ ...m, streaming: false }));
    } catch (err) {
      const stopped = controller.signal.aborted;
      // Quita la burbuja de Kiu si no alcanzo a escribir nada visible.
      setMessages((all) =>
        all.flatMap((m) => {
          if (m.id !== kiuId) return [m];
          return visibleText(m.text) ? [{ ...m, streaming: false }] : [];
        }),
      );
      if (stopped) return;
      if (err instanceof ApiError && err.status === 401) return onExpired();
      setMessages((m) => [...m, { id: nextId.current++, role: "error", text: (err as Error).message }]);
    } finally {
      abortRef.current = null;
      setTool(null);
      setBusy(false);
    }
  };

  const stop = () => abortRef.current?.abort();

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void send(input);
  };

  return (
    <section className="chat" aria-label="Conversación con Kiu">
      <div className="chat-toolbar">
        <McpConnect />
      </div>
      <p className="ssr-only" role="status">
        {busy ? "Kiu está respondiendo" : ""}
      </p>
      <div className="messages" ref={listRef} onScroll={onScroll}>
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

        {messages.map((m) => {
          const shown = m.role === "kiu" ? visibleText(m.text) : m.text;
          return (
            <div key={m.id} className={`msg ${m.role}`}>
              {m.role === "kiu" && AVATAR}
              <div className={`bubble${m.streaming && !shown && !tool ? " typing" : ""}`}>
                {m.role !== "kiu" ? (
                  <p>{m.text}</p>
                ) : shown ? (
                  <div className={m.streaming ? "caret" : undefined}>
                    <Markdown text={shown} />
                  </div>
                ) : m.streaming ? (
                  tool ? (
                    <span className="tool-status" role="status">
                      {toolLabel(tool)}
                    </span>
                  ) : (
                    <>
                      <span />
                      <span />
                      <span />
                    </>
                  )
                ) : null}
              </div>
            </div>
          );
        })}
        <div ref={endRef} />
      </div>

      <form className="composer" onSubmit={submit}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Pregúntale algo a Kiu…"
          maxLength={2000}
          aria-label="Tu pregunta"
          disabled={busy}
        />
        {busy ? (
          <button
            data-component="button"
            data-variant="outline"
            data-round="full"
            data-size="medium"
            type="button"
            className="stop"
            onClick={stop}
          >
            Detener
          </button>
        ) : (
          <button
            data-component="button"
            data-variant="primary"
            data-round="full"
            data-size="medium"
            type="submit"
            disabled={!input.trim()}
          >
            Enviar
          </button>
        )}
      </form>
      <p className="disclaimer">
        Kiu es una guía educativa. Verifica siempre en la documentación oficial antes de llevar algo a producción.
      </p>
    </section>
  );
}
