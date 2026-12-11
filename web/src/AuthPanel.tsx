import { useState, type FormEvent } from "react";
import { authErrorMessage, confirmSignUp, resendCode, signIn, signUp } from "./auth";

type Mode = "signin" | "signup" | "confirm";

export function AuthPanel({ onSignedIn }: { onSignedIn: (email: string) => void }) {
  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError("");
    setInfo("");
    try {
      await action();
    } catch (err) {
      const name = (err as { name?: string }).name;
      if (name === "UserNotConfirmedException") setMode("confirm");
      setError(authErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void run(async () => {
      if (mode === "signin") {
        await signIn(email, password);
        onSignedIn(email);
      } else if (mode === "signup") {
        await signUp(email, password);
        setMode("confirm");
        setInfo("Te enviamos un código de verificación a tu correo.");
      } else {
        await confirmSignUp(email, code);
        await signIn(email, password);
        onSignedIn(email);
      }
    });
  };

  const title = { signin: "Ingresa a Kiu", signup: "Crea tu cuenta", confirm: "Confirma tu correo" }[mode];

  return (
    <section className="card auth" aria-labelledby="auth-title">
      <h2 id="auth-title">{title}</h2>
      <form onSubmit={submit}>
        <label>
          Correo
          <input
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            disabled={mode === "confirm"}
          />
        </label>

        {mode !== "confirm" && (
          <label>
            Contraseña
            <input
              type="password"
              autoComplete={mode === "signin" ? "current-password" : "new-password"}
              required
              minLength={mode === "signup" ? 12 : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            {mode === "signup" && (
              <small>Mínimo 12 caracteres, con mayúscula, minúscula, número y símbolo.</small>
            )}
          </label>
        )}

        {mode === "confirm" && (
          <label>
            Código de verificación
            <input
              inputMode="numeric"
              autoComplete="one-time-code"
              required
              value={code}
              onChange={(e) => setCode(e.target.value)}
            />
          </label>
        )}

        {error && (
          <p className="notice error" role="alert">
            {error}
          </p>
        )}
        {info && <p className="notice info">{info}</p>}

        <button
          data-component="button"
          data-variant="primary"
          data-round="full"
          data-size="medium"
          data-fluid="full"
          type="submit"
          disabled={busy}
        >
          {busy ? "Un momento…" : { signin: "Ingresar", signup: "Crear cuenta", confirm: "Confirmar" }[mode]}
        </button>
      </form>

      <div className="auth-links">
        {mode === "signin" && (
          <button className="link" onClick={() => setMode("signup")}>
            ¿Primera vez? Crea tu cuenta
          </button>
        )}
        {mode !== "signin" && (
          <button className="link" onClick={() => setMode("signin")}>
            Ya tengo cuenta
          </button>
        )}
        {mode === "confirm" && (
          <button
            className="link"
            disabled={busy}
            onClick={() =>
              void run(async () => {
                await resendCode(email);
                setInfo("Enviamos un nuevo código.");
              })
            }
          >
            Reenviar código
          </button>
        )}
      </div>
    </section>
  );
}
