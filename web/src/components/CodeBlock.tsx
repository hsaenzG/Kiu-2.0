import { useState } from "react";

/** Bloque de codigo con boton para copiar. */
export function CodeBlock({ code, label }: { code: string; label: string }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <figure className="code-block">
      <figcaption>
        <span>{label}</span>
        <button data-component="button" data-variant="secondary" data-round="full" data-size="small" onClick={copy}>
          {copied ? "¡Copiado!" : "Copiar"}
        </button>
      </figcaption>
      <pre>
        <code>{code}</code>
      </pre>
    </figure>
  );
}
