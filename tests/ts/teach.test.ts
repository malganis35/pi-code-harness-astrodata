import assert from "node:assert/strict";
import { test } from "node:test";
import teach, { currentMode } from "../../extensions/teach/index.ts";

type Entry = { type: "custom"; customType: string; data: unknown };
type Handler = (event: unknown, ctx: unknown) => Promise<unknown>;

/** The extension with a fake Pi whose session keeps the entries it appends. */
function load(entries: Entry[] = []) {
  const handlers = new Map<string, Handler>();
  const commands = new Map<string, (args: string, ctx: unknown) => Promise<void>>();
  const notes: string[] = [];
  const status: (string | undefined)[] = [];
  teach({
    on: (name: string, handler: Handler) => handlers.set(name, handler),
    registerCommand: (name: string, options: { handler: never }) =>
      commands.set(name, options.handler),
    appendEntry: (customType: string, data: unknown) =>
      entries.push({ type: "custom", customType, data }),
  } as never);
  const ctx = {
    sessionManager: { getBranch: () => entries },
    ui: {
      notify: (text: string) => notes.push(text),
      setStatus: (_key: string, text: string | undefined) => status.push(text),
    },
  };
  const run = async (name: string, args = "") => commands.get(name)?.(args, ctx);
  const sections = async () => {
    const event = { systemPromptOptions: { sections: {} as Record<string, string> } };
    await handlers.get("before_agent_start")?.(event, ctx);
    return event.systemPromptOptions.sections;
  };
  /** What is added next to the user's request, if anything. */
  const reminder = async () => {
    const event = { systemPromptOptions: { sections: {} } };
    const result = await handlers.get("before_agent_start")?.(event, ctx);
    return (result as { message?: { content: string } } | undefined)?.message?.content;
  };
  const start = async () => handlers.get("session_start")?.({}, ctx);
  return {
    entries,
    notes,
    status,
    run,
    sections,
    reminder,
    start,
    mode: () => currentMode(ctx as never),
  };
}

test("no mode by default: nothing is added to the prompt", async () => {
  const pi = load();
  assert.deepEqual(await pi.sections(), {});
});

test("/explain turns on, and off again", async () => {
  const pi = load();
  await pi.run("explain");
  assert.equal(pi.mode(), "explain");
  assert.match((await pi.sections()).teaching ?? "", /explain/i);
  assert.equal(pi.status.at(-1), "mode: explain");
  await pi.run("explain");
  assert.equal(pi.mode(), undefined);
  assert.deepEqual(await pi.sections(), {});
  assert.equal(pi.status.at(-1), undefined);
});

test("one mode at a time, with explicit on and off", async () => {
  const pi = load();
  await pi.run("explain", "on");
  await pi.run("explain", "on");
  assert.equal(pi.mode(), "explain");
  await pi.run("learn");
  assert.equal(pi.mode(), "learn");
  assert.match((await pi.sections()).teaching ?? "", /TODO\(you\)/);
  await pi.run("explain", "off");
  assert.equal(pi.mode(), "learn", "turning another mode off changes nothing");
  await pi.run("learn", "off");
  assert.equal(pi.mode(), undefined);
});

test("an unknown argument changes nothing and says how to use the command", async () => {
  const pi = load();
  await pi.run("learn", "please");
  assert.equal(pi.mode(), undefined);
  assert.match(pi.notes.join(), /\/learn \[on\|off\]/);
});

test("the mode of a resumed session is shown again", async () => {
  const before = load();
  await before.run("learn");
  const after = load(before.entries);
  await after.start();
  assert.equal(after.mode(), "learn");
  assert.equal(after.status.at(-1), "mode: learn");
});

test("only learn mode reminds the model next to the request", async () => {
  const pi = load();
  assert.equal(await pi.reminder(), undefined);
  await pi.run("explain");
  assert.equal(await pi.reminder(), undefined);
  await pi.run("learn");
  assert.match((await pi.reminder()) ?? "", /TODO\(you\)/);
});
