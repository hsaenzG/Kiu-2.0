import { getIdToken } from "./auth";
import { config } from "./config";
import { createSseParser, type StreamEvent } from "./sse";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export interface StreamHandlers {
  onDelta: (text: string) => void;
  onTool: (name: string) => void;
}

const EXPIRED = "Tu sesión expiró. Vuelve a ingresar.";

/**
 * Envia un mensaje al agente y entrega la respuesta a medida que llega (SSE sobre fetch).
 * Resuelve cuando el servidor envia `done`. El user_id lo define el JWT en el servidor.
 * `signal` permite al usuario detener la respuesta.
 */
export async function askKiuStream(
  message: string,
  sessionId: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  // El autorizador del API de chat valida el ID token.
  const token = await getIdToken();
  if (!token) throw new ApiError(401, EXPIRED);
  let res: Response;
  try {
    res = await fetch(`${config.apiUrl}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: token },
      body: JSON.stringify({ message, session_id: sessionId }),
      signal,
    });
  } catch (err) {
    if (signal?.aborted) throw err;
    throw new ApiError(0, "No pudimos conectar con Kiu. Revisa tu conexión.");
  }

  if (!res.ok) {
    const data: { error?: string } = await res.json().catch(() => ({}));
    if (res.status === 401 || res.status === 403) throw new ApiError(401, EXPIRED);
    if (res.status === 429) throw new ApiError(429, data.error ?? "Alcanzaste el límite de consultas de tu plan.");
    if (res.status === 400) throw new ApiError(400, data.error ?? "Escribe una pregunta para continuar.");
    throw new ApiError(res.status, "Kiu tuvo un problema al responder. Inténtalo de nuevo en un momento.");
  }
  if (!res.body) throw new ApiError(500, "Tu navegador no soporta respuestas en streaming.");

  let finished = false;
  let failed = false;
  const parser = createSseParser((event: StreamEvent) => {
    if (event.type === "delta") handlers.onDelta(event.text);
    else if (event.type === "tool") handlers.onTool(event.name);
    else if (event.type === "done") finished = true;
    else if (event.type === "error") failed = true;
  });

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parser.push(decoder.decode(value, { stream: true }));
    }
    parser.push(decoder.decode());
    parser.flush();
  } catch (err) {
    if (signal?.aborted) throw err;
    throw new ApiError(0, "Se cortó la conexión mientras Kiu respondía. Inténtalo de nuevo.");
  }
  if (failed || !finished) {
    throw new ApiError(502, "Kiu tuvo un problema al responder. Inténtalo de nuevo en un momento.");
  }
}
