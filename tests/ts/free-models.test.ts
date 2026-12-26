import assert from "node:assert/strict";
import { test } from "node:test";
import {
  candidates,
  MAX_PROBES,
  probe,
  probeAll,
} from "../../extensions/free-models/openrouter.ts";

const entry = (id: string, parameters = ["tools"]) => ({ id, supported_parameters: parameters });
const known = () => true;

test("keeps free models that can use tools and that Pi knows", () => {
  const listed = [entry("a/x:free"), entry("a/paid"), entry("a/no-tools:free", [])];
  listed.push(entry("a/unknown:free"));
  const found = candidates({ data: listed }, (id) => id !== "a/unknown:free", "");
  assert.deepEqual(found, ["a/x:free"]);
});

test("filters on the given text and never tests more than the maximum", () => {
  const data = Array.from({ length: 20 }, (_, i) => entry(`vendor/m${i}:free`));
  data.push(entry("other/qwen:free"));
  assert.equal(candidates({ data }, known, "").length, MAX_PROBES);
  assert.deepEqual(candidates({ data }, known, "QWEN"), ["other/qwen:free"]);
});

test("copes with an unexpected answer", () => {
  assert.deepEqual(candidates({}, known, ""), []);
  assert.deepEqual(candidates(null, known, ""), []);
});

const answer = (status: number, body: unknown) =>
  (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;
const target = { baseUrl: "http://h/v1", key: "k", routing: { data_collection: "deny" } };

test("a model answers when it returns a choice", async () => {
  let sent: { url: string; body: Record<string, unknown>; auth: string | null } | undefined;
  const spy = (async (url: string, init: RequestInit) => {
    const auth = new Headers(init.headers).get("authorization");
    sent = { url, body: JSON.parse(String(init.body)), auth };
    return new Response(JSON.stringify({ choices: [{}] }));
  }) as typeof fetch;
  assert.equal(await probe("m:free", target, spy), undefined);
  assert.equal(sent?.url, "http://h/v1/chat/completions");
  assert.equal(sent?.auth, "Bearer k");
  assert.deepEqual(sent?.body.provider, { data_collection: "deny" });
  assert.equal(sent?.body.max_tokens, 16);
  assert.ok(Array.isArray(sent?.body.tools));
});

test("says why a model does not answer", async () => {
  const why = (status: number, body: unknown) => probe("m", target, answer(status, body));
  assert.equal(await why(429, {}), "busy (429)");
  assert.equal(
    await why(404, { error: { message: "data policy" } }),
    "not allowed by your privacy settings",
  );
  assert.equal(await why(404, { error: { message: "gone" } }), "unavailable (404)");
  assert.equal(await why(200, { error: { code: 502 } }), "unavailable (200)");
  const offline = (async () => {
    throw new Error("down");
  }) as typeof fetch;
  assert.equal(await probe("m", target, offline), "no answer (down)");
});

test("tests every model and keeps the order", async () => {
  const fetcher = (async (_url: string, init: RequestInit) => {
    const { model } = JSON.parse(String(init.body));
    return new Response(JSON.stringify({ choices: [{}] }), { status: model === "b" ? 429 : 200 });
  }) as typeof fetch;
  assert.deepEqual(await probeAll(["a", "b"], target, fetcher), [
    { id: "a", problem: undefined },
    { id: "b", problem: "busy (429)" },
  ]);
});
