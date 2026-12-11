import { QuotaExceededError } from "./quota.mjs";
import { MAX_MESSAGE_CHARS, deriveRuntimeSessionId, isValidConversationId, newConversationId } from "./session.mjs";
import { frame, parseRuntimeEvents } from "./sse.mjs";

const log = (level, msg, extra = {}) => console.log(JSON.stringify({ level, msg, ...extra }));

const header = (headers, name) => {
  for (const [k, v] of Object.entries(headers ?? {})) if (k.toLowerCase() === name) return v;
  return undefined;
};

function parseBody(event) {
  try {
    const raw = event.isBase64Encoded ? Buffer.from(event.body ?? "", "base64").toString("utf8") : (event.body ?? "");
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

// `respond(statusCode, headers)` devuelve un writable ({write, end}); en Lambda es
// awslambda.HttpResponseStream.from(...). `deps` se inyecta para poder probar sin AWS.
export async function handleChat(event, respond, deps) {
  const { quota, invokeRuntime, runtimeArn, allowedOrigins } = deps;
  const origin = header(event.headers, "origin");
  const cors = {
    Vary: "Origin",
    ...(origin && allowedOrigins.includes(origin) ? { "Access-Control-Allow-Origin": origin } : {}),
  };
  const json = (status, payload) => {
    const out = respond(status, { "Content-Type": "application/json", ...cors });
    out.write(JSON.stringify(payload));
    out.end();
  };

  const userId = event.requestContext?.authorizer?.claims?.sub;
  if (!userId) return json(401, { error: "No autorizado." });

  const body = parseBody(event);
  const message = typeof body.message === "string" ? body.message.trim() : "";
  if (!message) return json(400, { error: "'message' es obligatorio." });
  if (message.length > MAX_MESSAGE_CHARS) return json(400, { error: `'message' supera ${MAX_MESSAGE_CHARS} caracteres.` });

  let conversationId = body.session_id;
  if (conversationId === undefined || conversationId === null || conversationId === "") {
    conversationId = newConversationId();
  } else if (!isValidConversationId(conversationId)) {
    return json(400, { error: "'session_id' es invalido." });
  }

  try {
    await quota.reserve(userId);
  } catch (err) {
    if (err instanceof QuotaExceededError) {
      log("warn", "quota_exceeded", { user: userId });
      return json(429, { error: "Alcanzaste el limite de consultas de tu plan." });
    }
    log("error", "quota_reserve_failed", { err: err?.name });
    return json(503, { error: "Servicio no disponible. Intenta de nuevo." });
  }

  const refund = async () => {
    try {
      await quota.refund(userId);
    } catch (err) {
      log("error", "quota_refund_failed", { err: err?.name });
    }
  };

  let runtime;
  try {
    runtime = await invokeRuntime({
      agentRuntimeArn: runtimeArn,
      runtimeSessionId: deriveRuntimeSessionId(userId, conversationId),
      payload: JSON.stringify({ message, stream: true }),
    });
  } catch (err) {
    log("error", "runtime_invoke_failed", { err: err?.name });
    await refund();
    return json(502, { error: "El agente no esta disponible. Intenta de nuevo." });
  }

  const out = respond(200, {
    "Content-Type": "text/event-stream; charset=utf-8",
    "Cache-Control": "no-cache, no-transform",
    "X-Accel-Buffering": "no",
    ...cors,
  });
  let clientGone = false;
  const send = (event) => {
    if (clientGone) return;
    try {
      out.write(frame(event));
    } catch {
      clientGone = true; // sigue drenando el Runtime para cerrar bien la consulta
    }
  };

  send({ type: "meta", session_id: conversationId });
  let done = false;
  let chars = 0;
  try {
    if (!String(runtime.contentType ?? "").startsWith("text/event-stream")) throw new Error("contenido inesperado del Runtime");
    for await (const ev of parseRuntimeEvents(runtime.stream)) {
      if (ev.type === "error") break;
      if (ev.type === "delta") chars += ev.text.length;
      send(ev);
      if (ev.type === "done") {
        done = true;
        break;
      }
    }
  } catch (err) {
    log("error", "runtime_stream_failed", { err: err?.name });
  }

  if (!done) {
    await refund();
    send({ type: "error" });
  }
  log("info", "chat_finished", { user: userId, done, chars });
  try {
    out.end();
  } catch {
    /* cliente desconectado */
  }
}
