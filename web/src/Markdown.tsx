import bash from "highlight.js/lib/languages/bash";
import css from "highlight.js/lib/languages/css";
import diff from "highlight.js/lib/languages/diff";
import dockerfile from "highlight.js/lib/languages/dockerfile";
import go from "highlight.js/lib/languages/go";
import ini from "highlight.js/lib/languages/ini";
import java from "highlight.js/lib/languages/java";
import javascript from "highlight.js/lib/languages/javascript";
import json from "highlight.js/lib/languages/json";
import markdown from "highlight.js/lib/languages/markdown";
import python from "highlight.js/lib/languages/python";
import rust from "highlight.js/lib/languages/rust";
import sql from "highlight.js/lib/languages/sql";
import typescript from "highlight.js/lib/languages/typescript";
import xml from "highlight.js/lib/languages/xml";
import yaml from "highlight.js/lib/languages/yaml";
import { Children, isValidElement, useState, type ComponentProps, type ReactElement, type ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";

/**
 * Renderiza las respuestas del agente como Markdown (GFM): encabezados, listas anidadas y de
 * tareas, tablas, citas, cursiva, tachado, enlaces y bloques de codigo con resaltado.
 *
 * Seguridad: el contenido del modelo puede venir de paginas externas (no confiable).
 *  - No se interpreta HTML crudo (no hay rehype-raw): se muestra como texto.
 *  - Las imagenes se bloquean (evita pixeles de rastreo y exfiltracion por URL).
 *  - Solo enlaces http(s) o mailto; se abren con rel="noopener noreferrer".
 */

// Lenguajes registrados a mano: mantiene el bundle chico y evita la deteccion automatica.
const LANGUAGES = {
  bash,
  css,
  diff,
  dockerfile,
  go,
  ini,
  java,
  javascript,
  json,
  markdown,
  python,
  rust,
  sql,
  typescript,
  xml,
  yaml,
};
// Alias frecuentes en respuestas de modelos: lenguaje -> alias.
const ALIASES = {
  bash: ["sh", "shell", "zsh"],
  javascript: ["js", "jsx"],
  typescript: ["ts", "tsx"],
  python: ["py"],
  yaml: ["yml"],
  xml: ["html"],
  ini: ["toml", "tf", "hcl"],
  markdown: ["md"],
  go: ["golang"],
};

/** Texto plano de un nodo de React (para copiar el codigo ya resaltado). */
export function textOf(node: ReactNode): string {
  if (node === null || node === undefined || typeof node === "boolean") return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(textOf).join("");
  if (isValidElement(node)) return textOf((node.props as { children?: ReactNode }).children);
  return "";
}

function languageOf(children: ReactNode): string {
  const child = Children.toArray(children)[0];
  if (!isValidElement(child)) return "";
  const className = String((child as ReactElement<{ className?: string }>).props.className ?? "");
  return /language-([\w+-]+)/.exec(className)?.[1] ?? "";
}

function CodeBlock({ children }: { children?: ReactNode }) {
  const [copied, setCopied] = useState(false);
  const language = languageOf(children);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(textOf(children).replace(/\n$/, ""));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      /* sin permiso de portapapeles: no hay nada que hacer */
    }
  };
  return (
    <div className="codeblock">
      <div className="codeblock__bar">
        <span className="codeblock__lang">{language || "código"}</span>
        <button type="button" className="codeblock__copy" onClick={() => void copy()}>
          {copied ? "¡Copiado!" : "Copiar"}
        </button>
      </div>
      <pre tabIndex={0}>{children}</pre>
    </div>
  );
}

const SAFE_LINK = /^(https?:\/\/|mailto:)/i;

const components: Components = {
  pre: ({ children }) => <CodeBlock>{children}</CodeBlock>,
  a: ({ href, children }: ComponentProps<"a">) =>
    href && SAFE_LINK.test(href) ? (
      <a href={href} target="_blank" rel="noopener noreferrer">
        {children}
      </a>
    ) : (
      <>{children}</>
    ),
  // Sin imagenes: se muestra el texto alternativo.
  img: ({ alt }: ComponentProps<"img">) => (alt ? <span>{alt}</span> : null),
  table: ({ children }) => (
    <div className="md-table" tabIndex={0}>
      <table>{children}</table>
    </div>
  ),
  // La burbuja ya es un titulo de pagina: los encabezados se reducen a h3-h5.
  h1: ({ children }) => <h3>{children}</h3>,
  h2: ({ children }) => <h3>{children}</h3>,
  h3: ({ children }) => <h4>{children}</h4>,
  h4: ({ children }) => <h5>{children}</h5>,
  h5: ({ children }) => <h5>{children}</h5>,
  h6: ({ children }) => <h5>{children}</h5>,
};

const REMARK_PLUGINS = [remarkGfm];
const REHYPE_PLUGINS: ComponentProps<typeof ReactMarkdown>["rehypePlugins"] = [
  [rehypeHighlight, { languages: LANGUAGES, aliases: ALIASES, detect: false, plainText: ["text", "txt", "plain"] }],
];

export function Markdown({ text }: { text: string }) {
  return (
    <ReactMarkdown remarkPlugins={REMARK_PLUGINS} rehypePlugins={REHYPE_PLUGINS} components={components}>
      {text}
    </ReactMarkdown>
  );
}
