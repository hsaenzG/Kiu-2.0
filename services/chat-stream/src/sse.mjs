// Lee el SSE del Runtime y re-emite SOLO eventos de la lista blanca del contrato:
// delta | tool | done | error. Cualquier otra cosa se descarta.
export async function* parseRuntimeEvents(stream) {
  const decoder = new TextDecoder();
  let buffer = "";
  for await (const chunk of stream) {
    buffer += decoder.decode(chunk, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, idx).replace(/\r$/, "");
      buffer = buffer.slice(idx + 1);
      const event = parseLine(line);
      if (event) yield event;
    }
  }
  buffer += decoder.decode();
  const event = parseLine(buffer.replace(/\r$/, ""));
  if (event) yield event;
}

function parseLine(line) {
  if (!line.startsWith("data:")) return null;
  try {
    return sanitize(JSON.parse(line.slice(5).trim()));
  } catch {
    return null;
  }
}

export function sanitize(raw) {
  if (!raw || typeof raw !== "object") return null;
  switch (raw.type) {
    case "delta":
      return typeof raw.text === "string" && raw.text ? { type: "delta", text: raw.text } : null;
    case "tool":
      return typeof raw.name === "string" ? { type: "tool", name: raw.name.slice(0, 64) } : null;
    case "done":
      return { type: "done" };
    case "error":
      return { type: "error" };
    default:
      return null;
  }
}

export const frame = (event) => `data: ${JSON.stringify(event)}\n\n`;
