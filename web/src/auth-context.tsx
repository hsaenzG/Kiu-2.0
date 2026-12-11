import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { currentEmail, signOut } from "./auth";
import { isConfigured } from "./config";

interface AuthState {
  /** Correo de la sesion vigente, o null si no hay sesion. */
  email: string | null;
  /** true mientras se comprueba si ya hay una sesion guardada. */
  checking: boolean;
  setEmail: (email: string | null) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [email, setEmail] = useState<string | null>(null);
  const [checking, setChecking] = useState(isConfigured);

  useEffect(() => {
    if (!isConfigured) return;
    currentEmail()
      .then(setEmail)
      .catch(() => setEmail(null))
      .finally(() => setChecking(false));
  }, []);

  const logout = useCallback(() => {
    void signOut();
    setEmail(null);
  }, []);

  const value = useMemo(() => ({ email, checking, setEmail, logout }), [email, checking, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de <AuthProvider>");
  return ctx;
}
