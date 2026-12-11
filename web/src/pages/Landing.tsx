import { CodeBlock } from "../components/CodeBlock";
import { TokenCopy } from "../components/TokenCopy";
import { config } from "../config";
import {
  CHAT_FEATURES,
  CHAT_STEPS,
  FEATURES,
  MCP_STEPS,
  mcpRemoteConfig,
  PILLARS,
  PRINCIPLES,
  ROADMAP,
  TAGLINE,
} from "../content";
import { Link } from "../router";

function Hero() {
  return (
    <div className="hero" id="home">
      <div className="hero__bg" aria-hidden="true" />
      <img className="hero__map" src="/assets/map.webp" alt="" aria-hidden="true" />
      <header className="hero__grid">
        <div className="hero__content">
          <h1>
            <span className="hero__lead">{TAGLINE.lead}</span>
            <span className="hero__lead text-gradient">{TAGLINE.accent}</span>
          </h1>
          <p>
            Kiu es tu guía multi-cloud: explica servicios de AWS, Google Cloud y Microsoft Azure, compara
            arquitecturas y responde con fuentes. Úsala en el chat o conéctala como servidor MCP.
          </p>
          <div className="hero__actions">
            <Link to="/chat" data-component="button" data-size="medium" data-variant="primary" data-round="full">
              Habla con Kiu
            </Link>
            <Link to="/#mcp" data-component="button" data-size="medium" data-variant="outline" data-round="full">
              Usar como MCP
            </Link>
          </div>
        </div>

        <div className="hero__graphic">
          <img
            className="hero__kiu"
            src="/assets/brand/kiu-hero-1200.webp"
            srcSet="/assets/brand/kiu-hero-800.webp 800w, /assets/brand/kiu-hero-1200.webp 1200w"
            sizes="(max-width: 768px) 90vw, 600px"
            width="1200"
            height="800"
            alt="Kiu, un quetzal curioso volando entre tres rutas conectadas"
            fetchPriority="high"
          />
        </div>
      </header>
    </div>
  );
}

function About() {
  return (
    <section className="section container" aria-labelledby="about-title">
      <h2 id="about-title" className="ssr-only">
        ¿Qué es Kiu?
      </h2>
      <article className="about">
        <div className="about__image">
          <img
            src="/assets/brand/kiu-companion-800.webp"
            srcSet="/assets/brand/kiu-companion-520.webp 520w, /assets/brand/kiu-companion-800.webp 800w"
            sizes="(max-width: 960px) 60vw, 380px"
            width="800"
            height="1200"
            alt="Kiu, un quetzal posado en una rama junto a tres nodos conectados"
            loading="lazy"
          />
        </div>
        <div className="about__content">
          <h3 className="heading-2">Tu guía para navegar entre nubes</h3>
          <p className="paragraph">
            Kiu es un agente educativo multi-cloud que ayuda a developers a entender servicios, comparar
            arquitecturas y tomar decisiones técnicas con fuentes, herramientas y guardrails.
          </p>
          <p className="paragraph">
            Kiu no es el chatbot de un proveedor: es la capa de orientación que ayuda a navegar el ecosistema
            cloud. Hoy consulta en vivo la documentación oficial de AWS, Google Cloud y Microsoft Azure, y cita
            la fuente de cada respuesta.
          </p>
          <ul className="pillars" aria-label="Qué hace Kiu">
            {PILLARS.map((pillar) => (
              <li key={pillar}>{pillar}</li>
            ))}
          </ul>
        </div>
      </article>
    </section>
  );
}

function Features() {
  return (
    <section id="features" className="section container">
      <h2 className="heading-2 text-gradient centered">Funcionalidades de Kiu</h2>
      <p className="paragraph centered section__lead">
        Siete herramientas de solo lectura. Las mismas funcionan en el chat y como servidor MCP.
      </p>
      <ul className="features">
        {FEATURES.map((feature) => (
          <li key={feature.tool} className="feature">
            <code className="feature__tool">{feature.tool}</code>
            <h4 className="heading-4">{feature.title}</h4>
            <p className="paragraph">{feature.description}</p>
            <Link to="/chat" className="feature__example">
              Prueba: “{feature.example}”
            </Link>
          </li>
        ))}
      </ul>
      <h3 className="heading-4 centered features__subtitle">Además, en el chat</h3>
      <ul className="features features--four">
        {CHAT_FEATURES.map((feature) => (
          <li key={feature.title} className="feature feature--chat">
            <code className="feature__tool">{feature.label}</code>
            <h4 className="heading-4">{feature.title}</h4>
            <p className="paragraph">{feature.description}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function HowToUse() {
  return (
    <section id="usar" className="usage">
      <div className="container">
        <h2 className="heading-2 text-gradient centered">Dos formas de usar Kiu</h2>
        <div className="usage__grid">
          <article className="usage-card" aria-labelledby="usage-chat">
            <span className="badge badge--live">Disponible</span>
            <h3 id="usage-chat" className="heading-4">
              Como chat
            </h3>
            <p className="paragraph">La forma más rápida: conversa con Kiu desde el navegador.</p>
            <ol className="steps">
              {CHAT_STEPS.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
            <Link to="/chat" data-component="button" data-size="medium" data-variant="primary" data-round="full">
              Abrir el chat
            </Link>
          </article>

          <article className="usage-card" aria-labelledby="usage-mcp">
            <span className="badge badge--live">Disponible</span>
            <h3 id="usage-mcp" className="heading-4">
              Como servidor MCP
            </h3>
            <p className="paragraph">
              Lleva las herramientas de Kiu a tu editor o asistente favorito, sin salir de tu flujo de trabajo. Se conecta al servidor remoto con tu mismo usuario.
            </p>
            <a href="#mcp" data-component="button" data-size="medium" data-variant="outline" data-round="full">
              Ver cómo conectarlo
            </a>
          </article>
        </div>
      </div>
    </section>
  );
}

function Mcp() {
  return (
    <section id="mcp" className="section container">
      <h2 className="heading-2 centered">Kiu como servidor MCP</h2>
      <p className="paragraph centered section__lead">
        MCP (Model Context Protocol) permite que clientes como Kiro usen las herramientas de Kiu. El servidor
        corre en Amazon Bedrock AgentCore Runtime y se autentica con el mismo usuario del chat.
      </p>

      <div className="mcp">
        <div className="mcp__steps">
          <h3 className="heading-4">
            Conéctalo en 3 pasos <span className="badge badge--live">Remoto</span>
          </h3>
          <ol className="steps">
            {MCP_STEPS.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
          <TokenCopy />
        </div>
        <CodeBlock label="mcp.json (remoto)" code={mcpRemoteConfig(config.mcpUrl)} />
      </div>

      <div className="table-wrap">
        <table className="tools-table">
          <caption className="ssr-only">Herramientas del servidor MCP de Kiu</caption>
          <thead>
            <tr>
              <th scope="col">Herramienta</th>
              <th scope="col">Qué hace</th>
              <th scope="col">Modo</th>
            </tr>
          </thead>
          <tbody>
            {FEATURES.map((f) => (
              <tr key={f.tool}>
                <td>
                  <code>{f.tool}</code>
                </td>
                <td>{f.title}</td>
                <td>Solo lectura</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Principles() {
  return (
    <section className="principles">
      <div className="container">
        <h2 className="heading-2 text-gradient centered">Pensada para aprender con confianza</h2>
        <ul className="principles__grid">
          {PRINCIPLES.map((p) => (
            <li key={p.title} className="principle">
              <h3 className="heading-4">{p.title}</h3>
              <p className="paragraph">{p.description}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

function Roadmap() {
  return (
    <section id="roadmap" className="section container">
      <h2 className="heading-2 centered">Roadmap</h2>
      <ol className="roadmap">
        {ROADMAP.map((step) => (
          <li key={step.title} className="roadmap__step" data-status={step.status}>
            <span className="roadmap__phase">{step.phase}</span>
            <h3 className="heading-4">{step.title}</h3>
            <ul>
              {step.items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </section>
  );
}

function FinalCta() {
  return (
    <section className="cta container">
      <img
        src="/assets/brand/kiu-brand-mark-256.webp"
        srcSet="/assets/brand/kiu-brand-mark-256.webp 256w, /assets/brand/kiu-brand-mark-512.webp 512w"
        sizes="200px"
        width="256"
        height="256"
        alt=""
        aria-hidden="true"
        loading="lazy"
      />
      <div>
        <h2 className="heading-2 text-gradient">¿Lista para navegar la nube?</h2>
        <p className="paragraph">Pregúntale a Kiu por un servicio, compáralo con otra nube o revisa tu próximo plan.</p>
        <Link to="/chat" data-component="button" data-size="medium" data-variant="primary" data-round="full">
          Habla con Kiu
        </Link>
      </div>
    </section>
  );
}

export function Landing() {
  return (
    <>
      <Hero />
      <About />
      <Features />
      <HowToUse />
      <Mcp />
      <Principles />
      <Roadmap />
      <FinalCta />
    </>
  );
}
