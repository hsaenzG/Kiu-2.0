import { useEffect, useState } from "react";
import { useAuth } from "../auth-context";
import { NAV_LINKS } from "../content";
import { Link, useLocation } from "../router";
import { useTheme } from "../theme";

function ThemeIcon({ dark }: { dark: boolean }) {
  // En tema oscuro se muestra el sol (cambiar a claro); en claro, la luna.
  return dark ? (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
  ) : (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
    </svg>
  );
}

/** Navbar en pildora: transparente arriba y solida al hacer scroll. */
export function Navbar() {
  const { path } = useLocation();
  const { email, logout } = useAuth();
  const { theme, toggle } = useTheme();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => setOpen(false), [path]);

  const onChat = path === "/chat" || path === "/chat/";
  const dark = theme === "dark";

  return (
    <nav className="navbar" data-scrolled={scrolled || onChat} aria-label="Principal">
      <Link to="/" className="navbar__logo" aria-label="kiu, inicio">
        <img src="/assets/brand/kiu-avatar-96.webp" alt="" width="40" height="40" />
        <span className="wordmark">kiu</span>
      </Link>

      <ul className="navbar__links">
        {NAV_LINKS.map((link) => (
          <li key={link.to}>
            <Link to={link.to}>{link.title}</Link>
          </li>
        ))}
      </ul>

      <div className="navbar__actions">
        <button
          className="navbar__icon-btn"
          onClick={toggle}
          aria-label={dark ? "Cambiar a tema claro" : "Cambiar a tema oscuro"}
          title={dark ? "Tema claro" : "Tema oscuro"}
        >
          <ThemeIcon dark={dark} />
        </button>

        {onChat && email ? (
          <button className="navbar__pill navbar__pill--secondary" onClick={logout}>
            Salir
          </button>
        ) : (
          <Link to="/#mcp" className="navbar__pill navbar__pill--secondary navbar__hide-sm">
            Usar como MCP
          </Link>
        )}
        {!onChat && (
          <Link to="/chat" className="navbar__pill navbar__pill--primary">
            Habla con Kiu
          </Link>
        )}
        <button
          className="navbar__burger"
          aria-label="Abrir menú"
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            <path d="M4 6h16" />
            <path d="M7 12h13" />
            <path d="M10 18h10" />
          </svg>
        </button>
      </div>

      {open && (
        <div className="navbar__dropdown">
          {NAV_LINKS.map((link) => (
            <Link key={link.to} to={link.to}>
              {link.title}
            </Link>
          ))}
          <Link to="/chat">Habla con Kiu</Link>
        </div>
      )}
    </nav>
  );
}
