import { useEffect, useState, type AnchorHTMLAttributes, type MouseEvent } from "react";

/** Enrutador minimo basado en History API (dos paginas: "/" y "/chat"). */

const NAV_EVENT = "kiu:navigate";

export function navigate(to: string): void {
  window.history.pushState(null, "", to);
  window.dispatchEvent(new Event(NAV_EVENT));
}

function subscribe(listener: () => void): () => void {
  window.addEventListener("popstate", listener);
  window.addEventListener(NAV_EVENT, listener);
  return () => {
    window.removeEventListener("popstate", listener);
    window.removeEventListener(NAV_EVENT, listener);
  };
}

/** Ruta actual (sin hash) y hash actual; se actualizan en cada navegacion. */
export function useLocation(): { path: string; hash: string } {
  const [loc, setLoc] = useState({ path: window.location.pathname, hash: window.location.hash });
  useEffect(
    () =>
      subscribe(() => setLoc({ path: window.location.pathname, hash: window.location.hash })),
    [],
  );
  return loc;
}

/** Desplaza a la seccion indicada por el hash despues de cada navegacion. */
export function useScrollToHash(path: string, hash: string): void {
  useEffect(() => {
    if (!hash) {
      window.scrollTo({ top: 0 });
      return;
    }
    const id = decodeURIComponent(hash.slice(1));
    // Espera al render de la pagina antes de buscar la seccion.
    const timer = window.setTimeout(() => document.getElementById(id)?.scrollIntoView(), 30);
    return () => window.clearTimeout(timer);
  }, [path, hash]);
}

type LinkProps = Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> & { to: string };

/** Enlace interno sin recarga; los externos (http/mailto) se dejan al navegador. */
export function Link({ to, onClick, children, ...rest }: LinkProps) {
  const external = /^(https?:|mailto:)/.test(to);

  const handle = (e: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(e);
    if (e.defaultPrevented || external) return;
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    navigate(to);
  };

  return (
    <a
      href={to}
      onClick={handle}
      {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
      {...rest}
    >
      {children}
    </a>
  );
}
