import assert from "node:assert/strict";
import { test } from "node:test";
import { handleChat } from "../src/chat.mjs";
import { QuotaExceededError, createQuota } from "../src/quota.mjs";
import { deriveRuntimeSessionId } from "../src/session.mjs";
import { parseRuntimeEvents } from "../src/sse.mjs";

const enc = new TextEncoder();
async function* chunks(...parts) {
  for (const p of parts) yield enc.encode(p);
}
const sse = (...events) => events.map((e) => `data: ${JSON.stringify(e)}\n\n`);

function harness({ runtime, reserveError } = {}) {
  const calls = { reserve: 0, refund: 0, invoked: null };
  const out = { status: null, headers: null, body: "" };
  const respond = (status, headers) => {
    out.status = status;
    out.headers = headers;
    return { write: (s) => void (out.body += s), end: () => {} };
  };
  const deps = {
    runtimeArn: "arn:rt",
    allowedOrigins: ["https://kiu-ai.com"],
    quota: {
      reserve: async () => {
        calls.reserve++;
        if (reserveError) throw reserveError;
      },
      refund: async () => void calls.refund++,
    },
    invokeRuntime: async (args) => {
      calls.invoked = args;
      if (runtime instanceof Error) throw runtime;
      return runtime;
    },
  };
  return { calls, out, respond, deps };
}
const event = (body, sub = "user-123", origin = "https://kiu-ai.com") => ({
  headers: { Origin: origin },
  body: JSON.stringify(body),
  requestContext: { authorizer: { claims: sub ? { sub } : {} } },
});
const events = (body) => [...body.matchAll(/data: (.*)\n\n/g)].map((m) => JSON.parse(m[1]));

test("deriva el mismo id de sesion que Python", () => {
  assert.equal(
    deriveRuntimeSessionId("user-123", "conv-abcdef12"),
    "kiu-09c7b870ab1055eac69071ee2ff45b0195c277a79541ef821feec95cda4277bb",
  );
});

test("sin sub devuelve 401 y no toca la cuota", async () => {
  const h = harness();
  await handleChat(event({ message: "hola" }, null), h.respond, h.deps);
  assert.equal(h.out.status, 401);
  assert.equal(h.calls.reserve, 0);
});

test("valida mensaje y session_id", async () => {
  for (const body of [{}, { message: "  " }, { message: "x".repeat(4001) }, { message: "hola", session_id: "../x" }]) {
    const h = harness();
    await handleChat(event(body), h.respond, h.deps);
    assert.equal(h.out.status, 400);
    assert.equal(h.calls.reserve, 0);
  }
});

test("cuota agotada devuelve 429", async () => {
  const h = harness({ reserveError: new QuotaExceededError() });
  await handleChat(event({ message: "hola" }), h.respond, h.deps);
  assert.equal(h.out.status, 429);
  assert.equal(h.calls.invoked, null);
});

test("streaming exitoso reenvia solo eventos de la lista blanca", async () => {
  const h = harness({
    runtime: {
      contentType: "text/event-stream",
      stream: chunks(
        ...sse(
          { type: "tool", name: "kiu_web_search" },
          { type: "delta", text: "Hola" },
          { type: "reasoning", text: "SECRETO" },
          { type: "delta", text: " mundo" },
          { type: "done" },
        ),
      ),
    },
  });
  await handleChat(event({ message: "hola", session_id: "conv-abcdef12" }), h.respond, h.deps);
  assert.equal(h.out.status, 200);
  assert.equal(h.out.headers["Content-Type"], "text/event-stream; charset=utf-8");
  assert.equal(h.out.headers["Access-Control-Allow-Origin"], "https://kiu-ai.com");
  assert.ok(!h.out.body.includes("SECRETO"));
  assert.deepEqual(events(h.out.body).map((e) => e.type), ["meta", "tool", "delta", "delta", "done"]);
  assert.equal(h.calls.refund, 0);
  assert.equal(h.calls.invoked.runtimeSessionId, deriveRuntimeSessionId("user-123", "conv-abcdef12"));
  assert.deepEqual(JSON.parse(h.calls.invoked.payload), { message: "hola", stream: true });
});

test("eventos partidos entre chunks se reconstruyen", async () => {
  const text = sse({ type: "delta", text: "ñandú" }, { type: "done" }).join("");
  const bytes = enc.encode(text);
  const parts = [bytes.slice(0, 7), bytes.slice(7, 22), bytes.slice(22)];
  const got = [];
  for await (const e of parseRuntimeEvents(parts)) got.push(e);
  assert.deepEqual(got, [{ type: "delta", text: "ñandú" }, { type: "done" }]);
});

test("stream sin done reembolsa y emite error generico", async () => {
  const h = harness({ runtime: { contentType: "text/event-stream", stream: chunks(...sse({ type: "delta", text: "a" })) } });
  await handleChat(event({ message: "hola" }), h.respond, h.deps);
  assert.equal(h.calls.refund, 1);
  assert.equal(events(h.out.body).at(-1).type, "error");
});

test("error del Runtime reembolsa", async () => {
  const h = harness({ runtime: { contentType: "text/event-stream", stream: chunks(...sse({ type: "error", detail: "boom" })) } });
  await handleChat(event({ message: "hola" }), h.respond, h.deps);
  assert.equal(h.calls.refund, 1);
  assert.ok(!h.out.body.includes("boom"));
});

test("fallo al invocar devuelve 502 y reembolsa", async () => {
  const h = harness({ runtime: new Error("x") });
  await handleChat(event({ message: "hola" }), h.respond, h.deps);
  assert.equal(h.out.status, 502);
  assert.equal(h.calls.refund, 1);
});

test("origen no permitido no recibe cabecera CORS", async () => {
  const h = harness();
  await handleChat(event({}, "user-123", "https://evil.example"), h.respond, h.deps);
  assert.equal(h.out.headers["Access-Control-Allow-Origin"], undefined);
});

test("cuota: condicion atomica y limite configurable", async () => {
  const sent = [];
  const client = {
    send: async (cmd) => {
      sent.push(cmd.input);
      if (cmd.input.ExpressionAttributeValues[":limit"] === 0) {
        throw Object.assign(new Error("c"), { name: "ConditionalCheckFailedException" });
      }
    },
  };
  const ok = createQuota({ client, tableName: "t", freeLimit: 50 });
  await ok.reserve("u1");
  assert.deepEqual(sent[0].Key, { session_id: "user#u1", user_id: "u1" });
  assert.match(sent[0].ConditionExpression, /queries_used < :limit/);
  const full = createQuota({ client, tableName: "t", freeLimit: 0 });
  await assert.rejects(full.reserve("u1"), QuotaExceededError);
});
