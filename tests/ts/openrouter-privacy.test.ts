import assert from "node:assert/strict";
import { test } from "node:test";
import openrouterPrivacy, { withRouting } from "../../extensions/openrouter-privacy.ts";

test("adds the restriction when nothing is configured", () => {
  assert.deepEqual(withRouting({ model: "m" }, undefined), {
    model: "m",
    provider: { data_collection: "deny" },
  });
});

test("keeps the other routing preferences of models.json and of the request", () => {
  const out = withRouting({ provider: { only: ["a"] } }, { zdr: true });
  assert.deepEqual(out, { provider: { data_collection: "deny", zdr: true, only: ["a"] } });
});

test("an explicit choice in models.json wins over the default", () => {
  const out = withRouting({}, { data_collection: "allow" });
  assert.deepEqual(out, { provider: { data_collection: "allow" } });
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
