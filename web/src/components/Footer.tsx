import { Link } from "../router";

export function Footer() {
  return (
    <footer className="footer">
      <div className="footer__inner container">
        <div className="footer__brand">
          <img src="/assets/brand/kiu-brand-mark-256.webp" alt="" width="64" height="64" loading="lazy" />
          <div>
            <span className="wordmark">kiu</span>
            <p>Convierte la complejidad multi-cloud en decisiones técnicas comprensibles, verificables y accionables.</p>
          </div>
        </div>
        <ul className="footer__links">
          <li>
            <Link to="/chat">Habla con Kiu</Link>
          </li>
          <li>
            <Link to="/#mcp">Usar como MCP</Link>
          </li>
          <li>
            <Link to="/#roadmap">Roadmap</Link>
          </li>
        </ul>
      </div>
    </footer>
  );
}
