import { describe, expect, it } from "vitest";
import { createSseParser, visibleText, type StreamEvent } from "./sse";

const frame = (e: unknown) => `data: ${JSON.stringify(e)}\n\n`;

function parse(chunks: string[]): StreamEvent[] {
  const out: StreamEvent[] = [];
  const p = createSseParser((e) => out.push(e));
  chunks.forEach((c) => p.push(c));
  p.flush();
  return out;
}

describe("createSseParser", () => {
  it("emite eventos del contrato y descarta los desconocidos", () => {
    const events = parse([
      frame({ type: "delta", text: "Hola" }),
      frame({ type: "reasoning", text: "x" }),
      frame({ type: "done" }),
    ]);
    expect(events).toEqual([{ type: "delta", text: "Hola" }, { type: "done" }]);
  });

  it("reconstruye eventos partidos en cualquier byte", () => {
    const whole = frame({ type: "delta", text: "ñandú" }) + frame({ type: "done" });
    for (let cut = 1; cut < whole.length; cut++) {
      expect(parse([whole.slice(0, cut), whole.slice(cut)])).toEqual([
        { type: "delta", text: "ñandú" },
        { type: "done" },
      ]);
    }
  });

  it("ignora JSON invalido y campos con tipo incorrecto", () => {
    expect(parse(["data: {roto\n\n", frame({ type: "delta", text: 5 }), frame({ type: "meta", session_id: "abc" })])).toEqual([
      { type: "meta", session_id: "abc" },
    ]);
  });

  it("soporta CRLF", () => {
    expect(parse(['data: {"type":"done"}\r\n\r\n'])).toEqual([{ type: "done" }]);
  });
});

describe("visibleText", () => {
  it("deja intacto el texto normal", () => {
    expect(visibleText("Hola **mundo**")).toBe("Hola **mundo**");
  });
  it("quita bloques de razonamiento completos", () => {
    expect(visibleText("<thinking>pienso</thinking>Respuesta")).toBe("Respuesta");
  });
  it("oculta un bloque sin cerrar mientras llega", () => {
    expect(visibleText("<thinking>pienso aun")).toBe("");
    expect(visibleText("Hola<thinking>pienso")).toBe("Hola");
  });
  it("oculta una apertura parcial al final", () => {
    expect(visibleText("Hola <thin")).toBe("Hola ");
    expect(visibleText("a < b")).toBe("a < b");
  });
  it("es insensible a mayusculas", () => {
    expect(visibleText("<THINKING>x</THINKING>ok")).toBe("ok");
  });
});
