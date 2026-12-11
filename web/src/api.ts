import { getAccessToken } from "./auth";
import { config } from "./config";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Quita el razonamiento interno del modelo (<thinking>…</thinking>) para no mostrarlo al usuario. */
function stripReasoning(text: string): string {
  const clean = text.replace(/<thinking>[\s\S]*?<\/thinking>/gi, "").trim();
  return clean || text;
}

interface InvokeBody {
  response?: string;
  error?: string;
  correlation_id?: string;
}

/** Envia un mensaje al agente Kiu. El user_id lo define el JWT en el servidor, no este cliente. */
export async function askKiu(message: string, sessionId: string): Promise<string> {
  const token = await getAccessToken();
  if (!token) throw new ApiError(401, "Tu sesión expiró. Vuelve a ingresar.");

  let res: Response;
  try {
    res = await fetch(`${config.apiUrl}/invoke`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ message, session_id: sessionId }),
    });
  } catch {
    throw new ApiError(0, "No pudimos conectar con Kiu. Revisa tu conexión.");
  }

  const data: InvokeBody = await res.json().catch(() => ({}));
  if (res.ok && data.response) return stripReasoning(data.response);

  if (res.status === 401) throw new ApiError(401, "Tu sesión expiró. Vuelve a ingresar.");
  if (res.status === 429) throw new ApiError(429, data.error ?? "Alcanzaste el límite de consultas de tu plan.");
  if (res.status === 400) throw new ApiError(400, "Escribe una pregunta para continuar.");
  throw new ApiError(res.status, "Kiu tuvo un problema al responder. Inténtalo de nuevo en un momento.");
}
