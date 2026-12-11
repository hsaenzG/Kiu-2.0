/** Configuracion publica inlineada en build time por Vite (no contiene secretos). */
export const config = {
  apiUrl: (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, ""),
  userPoolId: import.meta.env.VITE_USER_POOL_ID ?? "",
  clientId: import.meta.env.VITE_USER_POOL_CLIENT_ID ?? "",
  /** URL del servidor MCP remoto (AgentCore Runtime). Opcional: solo para mostrar en la pagina. */
  mcpUrl: import.meta.env.VITE_MCP_URL ?? "",
};

export const isConfigured = Boolean(config.apiUrl && config.userPoolId && config.clientId);
