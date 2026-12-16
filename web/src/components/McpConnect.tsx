import { useRef, useState } from "react";
import { getAccessTokenInfo } from "../auth";
import { config } from "../config";
import { mcpRemoteConfig } from "../content";

type CopyState = "idle" | "copied" | "error";

function minutesLeft(expiresAt: number): number | null {
  if (!expiresAt) return null;
  return Math.max(0, Math.floor((expiresAt * 1000 - Date.now()) / 60000));
}

/**
 * Dialogo para conectar un cliente MCP (Kiro, Claude, etc.) con la cuenta del usuario.
 * El token se copia al portapapeles sin mostrarse nunca en pantalla.
 */
export function McpConnect() {
  const dialog = useRef<HTMLDialogElement>(null);
  const [minutes, setMinutes] = useState<number | null>(null);
  const [token, setToken] = useState<CopyState>("idle");
  const [url, setUrl] = useState<CopyState>("idle");
  const [snippet, setSnippet] = useState<CopyState>("idle");
  const [withToken, setWithToken] = useState<CopyState>("idle");

  const open = async () => {
    dialog.current?.showModal();
    const info = await getAccessTokenInfo().catch(() => null);
    setMinutes(info ? minutesLeft(info.expiresAt) : null);
  };
  const close = () => dialog.current?.close();

  const flash = (set: (s: CopyState) => void, state: CopyState) => {
    set(state);
    window.setTimeout(() => set("idle"), 2200);
  };
  const copy = async (text: string, set: (s: CopyState) => void) => {
    try {
      await navigator.clipboard.writeText(text);
      flash(set, "copied");
    } catch {
      flash(set, "error");
    }
  };
  const copyToken = async () => {
    try {
      // Siempre un token fresco: la libreria lo renueva si esta por vencer.
      const info = await getAccessTokenInfo();
      if (!info) throw new Error("sin sesion");
      await navigator.clipboard.writeText(info.token);
      setMinutes(minutesLeft(info.expiresAt));
      flash(setToken, "copied");
    } catch {
      flash(setToken, "error");
    }
  };

  // Configuracion completa con el token incluido: nunca se muestra, solo se copia.
  const copyConfigWithToken = async () => {
    try {
      const info = await getAccessTokenInfo();
      if (!info) throw new Error("sin sesion");
      await navigator.clipboard.writeText(mcpRemoteConfig(config.mcpUrl, info.token));
      setMinutes(minutesLeft(info.expiresAt));
      flash(setWithToken, "copied");
    } catch {
      flash(setWithToken, "error");
    }
  };

  const label = (state: CopyState, idle: string) =>
    state === "copied" ? "¡Copiado!" : state === "error" ? "No se pudo copiar" : idle;

  return (
    <>
      <button type="button" className="toolbar-btn" onClick={() => void open()}>
        Conectar por MCP
      </button>
      <dialog
        ref={dialog}
        className="mcp-dialog"
        aria-labelledby="mcp-dialog-title"
        onClick={(e) => e.target === dialog.current && close()}
      >
        <div className="mcp-dialog__body">
          <h2 id="mcp-dialog-title" className="heading-4">
            Conecta Kiu a tu editor
          </h2>
          <p className="paragraph">
            Usa tu sesión para que un cliente MCP (como Kiro) llame a las herramientas de Kiu. El token dura 1 hora;
            cuando venza, copia uno nuevo y reinicia el servidor MCP en tu editor.
          </p>

          <ol className="steps">
            <li>
              <span>Copia la URL del servidor.</span>
              <div className="mcp-dialog__row">
                <code className="mcp-dialog__value">{config.mcpUrl || "No configurada"}</code>
                <button type="button" className="toolbar-btn" disabled={!config.mcpUrl} onClick={() => void copy(config.mcpUrl, setUrl)}>
                  {label(url, "Copiar URL")}
                </button>
              </div>
            </li>
            <li>
              <span>
                Copia la configuración <strong>con tu token incluido</strong> y pégala en tu <code>mcp.json</code>{" "}
                (Kiro: <code>.kiro/settings/mcp.json</code>). Es lo más simple, porque las apps de escritorio no ven
                las variables de la terminal.
              </span>
              <div className="mcp-dialog__row">
                <button
                  type="button"
                  data-component="button"
                  data-variant="primary"
                  data-round="full"
                  data-size="medium"
                  onClick={() => void copyConfigWithToken()}
                >
                  {label(withToken, "Copiar configuración con mi token")}
                </button>
                <small role="status">
                  {minutes === null
                    ? "El token vence en aproximadamente 1 hora."
                    : minutes > 0
                      ? `El token vence en ${minutes} min. Vuelve aquí para copiar uno nuevo.`
                      : "El token vence en menos de 1 min."}
                </small>
              </div>
            </li>
            <li>
              <span>
                Alternativa: copia solo la configuración y define la variable <code>KIU_TOKEN</code> en el entorno
                donde se abre tu editor.
              </span>
              <div className="mcp-dialog__row">
                <button type="button" className="toolbar-btn" onClick={() => void copy(mcpRemoteConfig(config.mcpUrl), setSnippet)}>
                  {label(snippet, "Copiar configuración con variable")}
                </button>
                <button type="button" className="toolbar-btn" onClick={() => void copyToken()}>
                  {label(token, "Copiar solo el token")}
                </button>
              </div>
            </li>
          </ol>

          <div className="mcp-dialog__actions">
            <button type="button" className="toolbar-btn" onClick={close}>
              Cerrar
            </button>
          </div>
        </div>
      </dialog>
    </>
  );
}
