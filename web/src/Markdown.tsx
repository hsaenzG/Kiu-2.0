import { Fragment, type ReactNode } from "react";

/**
 * Renderizador minimo y seguro de las respuestas del agente.
 * Soporta **negrita**, `codigo`, [texto](https://url), URLs sueltas y listas con "- ".
 * Nunca usa innerHTML: todo se emite como nodos de React (texto escapado).
 */
const INLINE = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s)]+)/g;

function inline(text: string): ReactNode[] {
  return text.split(INLINE).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4)
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2)
      return <code key={i}>{part.slice(1, -1)}</code>;
    const link = /^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/.exec(part);
    if (link)
      return (
        <a key={i} href={link[2]} target="_blank" rel="noopener noreferrer">
          {link[1]}
        </a>
      );
    if (/^https?:\/\//.test(part))
      return (
        <a key={i} href={part} target="_blank" rel="noopener noreferrer">
          {part}
        </a>
      );
    return <Fragment key={i}>{part}</Fragment>;
  });
}

/**
 * Soporta parrafos, listas (- / 1.), encabezados (#..###) y bloques de codigo con ```.
 * Un bloque de codigo sin cerrar (respuesta en streaming) se muestra como codigo igualmente.
 */
export function Markdown({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;
  let code: string[] | null = null;
  const flushList = () => {
    if (!list) return;
    const { ordered, items } = list;
    const children = items.map((li, i) => <li key={i}>{inline(li)}</li>);
    blocks.push(ordered ? <ol key={`l-${blocks.length}`}>{children}</ol> : <ul key={`l-${blocks.length}`}>{children}</ul>);
    list = null;
  };
  const flushCode = () => {
    if (!code) return;
    blocks.push(
      <pre key={`c-${blocks.length}`} tabIndex={0}>
        <code>{code.join("\n")}</code>
      </pre>,
    );
    code = null;
  };
  for (const line of text.split("\n")) {
    if (/^\s*```/.test(line)) {
      if (code) flushCode();
      else {
        flushList();
        code = [];
      }
      continue;
    }
    if (code) {
      code.push(line);
      continue;
    }
    const heading = /^(#{1,3})\s+(.*)$/.exec(line);
    if (heading) {
      flushList();
      blocks.push(
        <p key={`h-${blocks.length}`} className="md-heading">
          <strong>{inline(heading[2] ?? "")}</strong>
        </p>,
      );
      continue;
    }
    const item = /^\s*(?:([-*])|(\d+)[.)])\s+(.*)$/.exec(line);
    if (item) {
      const ordered = item[2] !== undefined;
      if (list && list.ordered !== ordered) flushList();
      list ??= { ordered, items: [] };
      list.items.push(item[3] ?? "");
      continue;
    }
    flushList();
    if (line.trim()) blocks.push(<p key={`p-${blocks.length}`}>{inline(line)}</p>);
  }
  flushList();
  flushCode();
  return <>{blocks}</>;
}
