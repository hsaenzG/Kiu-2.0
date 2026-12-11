import { CognitoAuth, sessionStorageAdapter } from "amazon-cognito-identity-js";
import { config } from "./config";

// Login SRP contra el app client "kiu-web": la contrasena nunca viaja a Cognito.
// Los tokens viven en sessionStorage: se borran al cerrar la pestana.
const auth = new CognitoAuth({
  userPoolId: config.userPoolId || "us-east-1_placeholder",
  clientId: config.clientId || "placeholder",
  tokenStorage: sessionStorageAdapter,
});

/** Error con `name` estable para mapear a un mensaje en `authErrorMessage`. */
function stepError(name: string): Error {
  const err = new Error(name);
  err.name = name;
  return err;
}

export async function signIn(email: string, password: string): Promise<void> {
  await auth.signOut().catch(() => undefined); // evita UserAlreadyAuthenticatedException
  const out = await auth.signIn({ username: email, password });
  if (out.isSignedIn) return;

  const step = out.nextStep.signInStep;
  if (step === "CONFIRM_SIGN_UP") throw stepError("UserNotConfirmedException");
  if (step === "CONFIRM_SIGN_IN_WITH_NEW_PASSWORD_REQUIRED") throw stepError("NEW_PASSWORD_REQUIRED");
  throw stepError("MFA_REQUIRED");
}

export async function signUp(email: string, password: string): Promise<void> {
  await auth.signUp({ username: email, password, options: { userAttributes: { email } } });
}

export async function confirmSignUp(email: string, code: string): Promise<void> {
  await auth.confirmSignUp({ username: email, confirmationCode: code.trim() });
}

export async function resendCode(email: string): Promise<void> {
  await auth.resendSignUpCode({ username: email });
}

/** Correo de la sesion vigente (se renueva sola con el refresh token) o null si no hay sesion. */
export async function currentEmail(): Promise<string | null> {
  const { tokens } = await auth.fetchAuthSession();
  if (!tokens) return null;
  const email = tokens.idToken?.payload["email"];
  return typeof email === "string" ? email : "tu cuenta";
}

export async function getAccessToken(): Promise<string | null> {
  const { tokens } = await auth.fetchAuthSession();
  return tokens?.accessToken.toString() ?? null;
}

/** ID token: lo valida el autorizador del API de chat (el MCP usa el token de acceso). */
export async function getIdToken(): Promise<string | null> {
  const { tokens } = await auth.fetchAuthSession();
  return tokens?.idToken?.toString() ?? null;
}

export interface AccessTokenInfo {
  token: string;
  /** Epoch en segundos en que vence (claim `exp`). */
  expiresAt: number;
}

/** Token de acceso vigente (se renueva solo) y su vencimiento, para el dialogo de conexion MCP. */
export async function getAccessTokenInfo(): Promise<AccessTokenInfo | null> {
  const { tokens } = await auth.fetchAuthSession();
  if (!tokens) return null;
  const exp = tokens.accessToken.payload["exp"];
  return { token: tokens.accessToken.toString(), expiresAt: typeof exp === "number" ? exp : 0 };
}

export async function signOut(): Promise<void> {
  await auth.signOut().catch(() => undefined);
}

/** Traduce los errores de Cognito a mensajes claros en espanol. */
export function authErrorMessage(err: unknown): string {
  const e = err as { name?: string; message?: string };
  const map: Record<string, string> = {
    NotAuthorizedException: "Correo o contraseña incorrectos.",
    UserNotFoundException: "Correo o contraseña incorrectos.",
    UserNotConfirmedException: "Tu cuenta aún no está confirmada. Revisa el código en tu correo.",
    UsernameExistsException: "Ya existe una cuenta con ese correo.",
    InvalidPasswordException:
      "La contraseña debe tener al menos 12 caracteres, con mayúscula, minúscula, número y símbolo.",
    CodeMismatchException: "El código no es correcto.",
    ExpiredCodeException: "El código expiró. Pide uno nuevo.",
    LimitExceededException: "Demasiados intentos. Espera unos minutos.",
    TooManyRequestsException: "Demasiados intentos. Espera unos minutos.",
    NEW_PASSWORD_REQUIRED: "Debes cambiar tu contraseña antes de continuar.",
    MFA_REQUIRED: "Tu cuenta tiene MFA activado; esta versión aún no lo soporta.",
  };
  return map[e?.name ?? ""] ?? "No pudimos completar la acción. Inténtalo de nuevo.";
}
