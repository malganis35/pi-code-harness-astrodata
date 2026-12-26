import assert from "node:assert/strict";
import { test } from "node:test";
import openrouterPrivacy, { withRouting } from "../../extensions/openrouter-privacy.ts";

test("adds nothing when nothing is configured", () => {
  assert.deepEqual(withRouting({ model: "m" }, undefined), { model: "m" });
});

test("keeps the other routing preferences of models.json and of the request", () => {
  const out = withRouting({ provider: { only: ["a"] } }, { zdr: true });
  assert.deepEqual(out, { provider: { zdr: true, only: ["a"] } });
});

test("sends a restriction written in models.json", () => {
  const out = withRouting({}, { data_collection: "deny" });
  assert.deepEqual(out, { provider: { data_collection: "deny" } });
});

test("registers only the API that Pi does not restrict by itself", () => {
  const calls: unknown[][] = [];
  openrouterPrivacy({ registerProvider: (...args: unknown[]) => calls.push(args) } as never);
  assert.equal(calls.length, 1);
  assert.equal(calls[0]?.[0], "openrouter");
  const config = calls[0]?.[1] as { api: string; streamSimple: unknown };
  assert.equal(config.api, "anthropic-messages");
  assert.equal(typeof config.streamSimple, "function");
});
