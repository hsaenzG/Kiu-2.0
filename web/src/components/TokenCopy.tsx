import { useState } from "react";
import { getAccessToken } from "../auth";
import { useAuth } from "../auth-context";
import { isConfigured } from "../config";
import { Link } from "../router";

/**
 * Copia el token de acceso del usuario al portapapeles SIN mostrarlo en pantalla.
 * El token dura 1 hora y solo sirve para el servidor MCP y el API de Kiu.
 */
export function TokenCopy() {
  const { email } = useAuth();
  const [state, setState] = useState<"idle" | "copied" | "error">("idle");

  if (!isConfigured) return null;

  if (!email) {
    return (
      <p className="note">
        <span className="badge badge--soon">Necesitas ingresar</span>
        <Link to="/chat">Ingresa o crea tu cuenta</Link> para copiar tu token.
      </p>
    );
  }

  const copy = async () => {
    try {
      const token = await getAccessToken();
      if (!token) throw new Error("sin sesión");
      await navigator.clipboard.writeText(token);
      setState("copied");
    } catch {
      setState("error");
    }
    window.setTimeout(() => setState("idle"), 2500);
  };

  return (
    <div className="token-copy">
      <button
        data-component="button"
        data-variant="primary"
        data-round="full"
        data-size="medium"
        onClick={copy}
      >
        {state === "copied" ? "¡Token copiado!" : "Copiar mi token de acceso"}
      </button>
      <small role="status">
        {state === "error"
          ? "No pudimos copiarlo. Vuelve a ingresar e inténtalo de nuevo."
          : `Sesión de ${email}. Válido por 1 hora; no lo compartas.`}
      </small>
    </div>
  );
}
