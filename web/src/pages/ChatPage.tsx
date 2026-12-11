import { AuthPanel } from "../AuthPanel";
import { useAuth } from "../auth-context";
import { Chat } from "../Chat";
import { isConfigured } from "../config";

/** Pagina del chat: pide acceso y, con sesion, muestra la conversacion con Kiu. */
export function ChatPage() {
  const { email, checking, setEmail, logout } = useAuth();

  let body;
  if (!isConfigured) {
    body = (
      <p className="notice error" role="alert">
        Falta la configuración del sitio (API y Cognito). Revisa las variables VITE_* del despliegue.
      </p>
    );
  } else if (checking) {
    body = <p className="loading">Cargando…</p>;
  } else if (email) {
    body = <Chat onExpired={logout} />;
  } else {
    body = (
      <div className="gate">
        <div className="gate__intro">
          <img
            src="/assets/brand/kiu-brand-mark-256.webp"
            srcSet="/assets/brand/kiu-brand-mark-256.webp 256w, /assets/brand/kiu-brand-mark-512.webp 512w"
            sizes="200px"
            width="200"
            height="200"
            alt="Kiu, un quetzal curioso con tres nodos conectados"
          />
          <h1>
            Habla con <span className="text-gradient">Kiu</span>
          </h1>
          <p className="paragraph">
            Ingresa o crea tu cuenta gratuita para preguntar por servicios de cualquier nube, compararlos
            y revisar tus planes de infraestructura.
          </p>
        </div>
        <AuthPanel onSignedIn={setEmail} />
      </div>
    );
  }

  return (
    <main className="chat-page container">
      <h1 className="ssr-only">Chat con Kiu</h1>
      {body}
    </main>
  );
}
