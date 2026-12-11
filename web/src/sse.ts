/** Eventos del contrato SSE del servidor (ADR-020). Cualquier otro tipo se ignora. */
export type StreamEvent =
  | { type: "meta"; session_id: string }
  | { type: "delta"; text: string }
  | { type: "tool"; name: string }
  | { type: "done" }
  | { type: "error" };

function toEvent(raw: unknown): StreamEvent | null {
  if (!raw || typeof raw !== "object") return null;
  const e = raw as Record<string, unknown>;
  switch (e["type"]) {
    case "meta":
      return typeof e["session_id"] === "string" ? { type: "meta", session_id: e["session_id"] } : null;
    case "delta":
      return typeof e["text"] === "string" ? { type: "delta", text: e["text"] } : null;
    case "tool":
      return typeof e["name"] === "string" ? { type: "tool", name: e["name"] } : null;
    case "done":
      return { type: "done" };
    case "error":
      return { type: "error" };
    default:
      return null;
  }
}

/** Parser incremental: acepta trozos de texto en cualquier corte y emite eventos completos. */
export function createSseParser(onEvent: (event: StreamEvent) => void) {
  let buffer = "";
  const line = (l: string) => {
    if (!l.startsWith("data:")) return;
    try {
      const event = toEvent(JSON.parse(l.slice(5).trim()));
      if (event) onEvent(event);
    } catch {
      /* linea incompleta o ajena: se ignora */
    }
  };
  return {
    push(chunk: string) {
      buffer += chunk;
      let idx: number;
      while ((idx = buffer.indexOf("\n")) >= 0) {
        line(buffer.slice(0, idx).replace(/\r$/, ""));
        buffer = buffer.slice(idx + 1);
      }
    },
    flush() {
      line(buffer.replace(/\r$/, ""));
      buffer = "";
    },
  };
}

const OPEN = "<thinking>";
const CLOSE = "</thinking>";

/**
 * Texto que se le muestra al usuario: quita el razonamiento interno del modelo
 * (<thinking>…</thinking>), incluso mientras llega por partes (bloque sin cerrar
 * o etiqueta de apertura incompleta al final).
 */
export function visibleText(raw: string): string {
  let out = raw.replace(/<thinking>[\s\S]*?<\/thinking>/gi, "");
  const open = out.toLowerCase().indexOf(OPEN);
  if (open >= 0) out = out.slice(0, open);
  // Prefijo parcial de "<thinking>" al final (p. ej. "<thin"): se oculta hasta saber que es.
  const lower = out.toLowerCase();
  for (let n = OPEN.length - 1; n > 0; n--) {
    if (lower.endsWith(OPEN.slice(0, n))) {
      out = out.slice(0, out.length - n);
      break;
    }
  }
  return out.replace(CLOSE, "").trimStart();
}
