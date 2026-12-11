import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { Markdown, textOf } from "./Markdown";

const html = (text: string) => renderToStaticMarkup(<Markdown text={text} />);

describe("Markdown", () => {
  it("renderiza formato en linea", () => {
    const out = html("**negrita**, *cursiva*, ~~tachado~~ y `codigo`");
    expect(out).toContain("<strong>negrita</strong>");
    expect(out).toContain("<em>cursiva</em>");
    expect(out).toContain("<del>tachado</del>");
    expect(out).toContain("<code>codigo</code>");
  });

  it("reduce los encabezados a h3-h5", () => {
    const out = html("# Uno\n## Dos\n### Tres");
    expect(out).toContain("<h3>Uno</h3>");
    expect(out).toContain("<h3>Dos</h3>");
    expect(out).toContain("<h4>Tres</h4>");
    expect(out).not.toContain("<h1");
  });

  it("renderiza listas anidadas, ordenadas y de tareas", () => {
    const out = html("1. a\n2. b\n   - sub\n\n- [x] hecho\n- [ ] pendiente");
    expect(out).toContain("<ol>");
    expect(out).toContain("<ul>");
    expect(out).toMatch(/<ul>\s*<li>sub/);
    expect(out).toContain('type="checkbox"');
  });

  it("renderiza tablas dentro de un contenedor con scroll", () => {
    const out = html("| a | b |\n|---|---|\n| 1 | 2 |");
    expect(out).toContain('class="md-table"');
    expect(out).toContain("<th>a</th>");
    expect(out).toContain("<td>2</td>");
  });

  it("renderiza citas y reglas", () => {
    const out = html("> nota\n\n---\n\ntexto");
    expect(out).toContain("<blockquote>");
    expect(out).toContain("<hr/>");
  });
});

describe("bloques de codigo", () => {
  const code = "```python\ndef hola():\n    return 'hi'\n```";

  it("muestra el lenguaje, el boton de copiar y resalta la sintaxis", () => {
    const out = html(code);
    expect(out).toContain('class="codeblock"');
    expect(out).toContain('<span class="codeblock__lang">python</span>');
    expect(out).toContain("Copiar");
    expect(out).toContain("hljs-keyword");
    expect(out).toContain("hljs-string");
  });

  it("acepta alias de lenguaje", () => {
    expect(html("```sh\nls -la\n```")).toContain("hljs");
    expect(html("```ts\nconst a: number = 1\n```")).toContain("hljs-keyword");
  });

  it("no falla con lenguajes desconocidos ni sin lenguaje", () => {
    expect(html("```cobol\nMOVE 1 TO X\n```")).toContain("MOVE 1 TO X");
    const plain = html("```\nsolo texto\n```");
    expect(plain).toContain("solo texto");
    expect(plain).toContain(">código<");
  });

  it("un bloque sin cerrar (streaming) se muestra como codigo", () => {
    const out = html("Mira:\n\n```js\nconst x = 1;");
    expect(out).toContain('class="codeblock"');
    expect(out).toContain("const");
  });

  it("textOf recupera el codigo plano aunque este resaltado", () => {
    const out = html(code);
    expect(out).toContain("hljs");
    expect(textOf(<span>a<b>b</b>{["c", 1]}</span>)).toBe("abc1");
  });

  it("escapa el codigo con HTML", () => {
    const out = html('```html\n<script>alert(1)</script>\n```');
    expect(out).not.toContain("<script>");
    expect(out).toContain("&lt;");
  });
});

describe("seguridad", () => {
  it("no interpreta HTML crudo", () => {
    const out = html('<script>alert(1)</script> <img src=x onerror=alert(1)> <b onclick="x()">hola</b>');
    // Se muestra como texto escapado: no se crea ningun elemento ni atributo real.
    expect(out).toContain("&lt;script&gt;");
    expect(out).not.toMatch(/<(script|img|b)[\s>]/);
    expect(out).not.toMatch(/<[^>]*\sonclick=/);
  });

  it("bloquea imagenes de markdown y deja el texto alternativo", () => {
    const out = html("![logo](https://evil.example/pixel.png)");
    expect(out).not.toContain("<img");
    expect(out).not.toContain("evil.example");
    expect(out).toContain("logo");
  });

  it("enlaces http(s) se abren de forma segura", () => {
    const out = html("[docs](https://docs.aws.amazon.com/x)");
    expect(out).toContain('href="https://docs.aws.amazon.com/x"');
    expect(out).toContain('target="_blank"');
    expect(out).toContain('rel="noopener noreferrer"');
  });

  it("neutraliza javascript: y data:", () => {
    expect(html("[x](javascript:alert(1))")).not.toContain("javascript:");
    expect(html("[x](data:text/html;base64,AAAA)")).not.toContain("data:");
  });

  it("enlaza URLs sueltas (autolink)", () => {
    expect(html("ver https://learn.microsoft.com/azure")).toContain('href="https://learn.microsoft.com/azure"');
  });
});
