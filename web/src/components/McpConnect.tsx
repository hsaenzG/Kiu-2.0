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
            Usa tu sesión para que un cliente MCP (como Kiro) llame a las herramientas de Kiu. Pega el token en
            la variable de entorno <code>KIU_TOKEN</code>.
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
                Agrega esta configuración a tu <code>mcp.json</code>.
              </span>
              <div className="mcp-dialog__row">
                <button type="button" className="toolbar-btn" onClick={() => void copy(mcpRemoteConfig(config.mcpUrl), setSnippet)}>
                  {label(snippet, "Copiar configuración")}
                </button>
              </div>
            </li>
            <li>
              <span>Copia tu token de acceso. No se muestra en pantalla; trátalo como una contraseña.</span>
              <div className="mcp-dialog__row">
                <button
                  type="button"
                  data-component="button"
                  data-variant="primary"
                  data-round="full"
                  data-size="medium"
                  onClick={() => void copyToken()}
                >
                  {label(token, "Copiar mi token")}
                </button>
                <small role="status">
                  {minutes === null
                    ? "Vence en aproximadamente 1 hora."
                    : minutes > 0
                      ? `Vence en ${minutes} min. Vuelve aquí para copiar uno nuevo.`
                      : "Vence en menos de 1 min."}
                </small>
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
