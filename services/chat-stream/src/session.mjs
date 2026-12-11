import { createHash, randomUUID } from "node:crypto";

const CONVERSATION_ID = /^[A-Za-z0-9-]{8,64}$/;
export const MAX_MESSAGE_CHARS = 4000;

export const isValidConversationId = (v) => typeof v === "string" && CONVERSATION_ID.test(v);
export const newConversationId = () => randomUUID();

// Debe coincidir con kiu.agent.runtime_client.derive_runtime_session_id (Python).
export function deriveRuntimeSessionId(userId, conversationId) {
  const digest = createHash("sha256").update(`${userId}\x1f${conversationId}`, "utf8").digest("hex");
  return `kiu-${digest}`;
}
