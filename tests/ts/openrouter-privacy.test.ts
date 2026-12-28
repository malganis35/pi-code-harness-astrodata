import assert from "node:assert/strict";
import { test } from "node:test";
import openrouterPrivacy, {
  configRejected,
  guardPayload,
  status,
  withRouting,
} from "../../extensions/openrouter-privacy.ts";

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

const REJECTED = "Invalid models.json schema:\n  - /providers/x\n\nFile: models.json";
const model = (value?: string) => ({
  provider: "openrouter",
  compat: value ? { openRouterRouting: { data_collection: value } } : undefined,
});
const collection = (payload: unknown) =>
  (payload as { provider: { data_collection: string } }).provider.data_collection;

test("denies when nothing is configured, and sends an allow that was asked for", () => {
  assert.equal(collection(guardPayload({}, undefined, undefined)), "deny");
  assert.equal(collection(guardPayload({}, { data_collection: "allow" }, undefined)), "allow");
});

test("blocks when Pi rejected the settings of OpenRouter, without quoting anything", () => {
  const secret = { messages: ["private text"] };
  for (const error of [
    REJECTED,
    "Failed to parse models.json: Unexpected token sk-123",
    "Failed to load models.json: EACCES",
    'Provider "openrouter": no authentication method configured.',
  ]) {
    assert.equal(configRejected(error), true, error);
    assert.throws(
      () => guardPayload(secret, { data_collection: "allow" }, error),
      (thrown: Error) =>
        /models\.json/.test(thrown.message) && !/private|sk-123/.test(thrown.message),
    );
  }
});

test("does not block for an error that leaves the OpenRouter settings in place", () => {
  for (const error of [undefined, 'Provider "lmstudio": bad', "Availability refresh: offline"]) {
    assert.equal(configRejected(error), false, String(error));
  }
});

test("blocks a value that is neither allow nor deny", () => {
  assert.throws(() => guardPayload({}, { data_collection: "denny" }, undefined), /allow or deny/);
  const own = { provider: { data_collection: "yes" } };
  assert.throws(() => guardPayload(own, undefined, undefined), /allow or deny/);
});

test("says what is in force and where it comes from", () => {
  assert.match(status([model()], undefined), /DENY[\s\S]*harness default/);
  assert.match(status([model("deny")], undefined), /DENY[\s\S]*models\.json/);
  assert.match(status([model("allow")], undefined), /ALLOW[\s\S]*models\.json/);
  assert.match(status([model("deny"), model("allow")], undefined), /DENY, except 1 model/);
  assert.match(status([model("deny")], REJECTED), /BLOCKED/);
});

test("wraps the OpenRouter provider once per runtime, at session start", () => {
  const registered: object[] = [];
  const commands: string[] = [];
  const handlers: ((event: unknown, ctx: unknown) => void)[] = [];
  let current: object = { id: "openrouter", stream: () => 0, streamSimple: () => 0 };
  openrouterPrivacy({
    registerProvider: (provider: object) => {
      current = provider;
      registered.push(provider);
    },
    registerCommand: (name: string) => commands.push(name),
    on: (_name: string, handler: (event: unknown, ctx: unknown) => void) => handlers.push(handler),
  } as never);
  assert.equal(registered.length, 0);
  const ctx = { modelRegistry: { getProvider: () => current, getError: () => undefined } };
  for (const handler of [...handlers, ...handlers]) handler({}, ctx);
  assert.equal(registered.length, 1);
  assert.deepEqual(commands, ["privacy"]);
});
