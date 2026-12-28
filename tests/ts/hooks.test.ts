/** The user's hooks, with a fake Pi: nothing is executed. */
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { test } from "node:test";
import { parseRules } from "../../extensions/guard/config.ts";
import hooks, { MAX_ROUNDS } from "../../extensions/hooks/index.ts";

type Result = { code: number; stdout?: string; killed?: boolean };
type Handler = (event: unknown, ctx: unknown) => Promise<unknown>;

const HOOKS = [
  { event: "session_start", command: ["start"] },
  { event: "after_edit", match: "**/*.sql", command: ["lint", "{file}"] },
  { event: "before_settle", match: "models/**", command: ["parse"], timeout: 300 },
  { event: "needs_attention", command: ["ring"] },
];

/** A session with its own agent folder. `answers` replies to the questions, in order. */
async function session(
  list: object[] = HOOKS,
  answers: boolean[] = [true, true],
  over: {
    result?: (line: string) => Result;
    trusted?: boolean;
    hasUI?: boolean;
    dir?: string;
  } = {},
) {
  const agentDir = over.dir ?? mkdtempSync(join(tmpdir(), "hooks-agent-"));
  const cwd = mkdtempSync(join(tmpdir(), "hooks-work-"));
  writeFileSync(join(agentDir, "harness.json"), JSON.stringify({ hooks: list }));
  process.env.PI_CODING_AGENT_DIR = agentDir;
  const handlers = new Map<string, Handler>();
  const ran: string[] = [];
  const timeouts: number[] = [];
  const asked: string[] = [];
  const notes: string[] = [];
  hooks({
    on: (name: string, handler: Handler) => handlers.set(name, handler),
    registerCommand: () => {},
    exec: async (command: string, args: string[], options: { timeout: number }) => {
      const line = [command, ...args].join(" ");
      ran.push(line);
      timeouts.push(options.timeout);
      return { stdout: "", stderr: "", killed: false, ...(over.result?.(line) ?? { code: 0 }) };
    },
  } as never);
  const ctx = {
    cwd,
    hasUI: over.hasUI ?? true,
    isProjectTrusted: () => over.trusted ?? true,
    ui: {
      notify: (text: string) => notes.push(text),
      confirm: async (title: string) => {
        asked.push(title);
        return answers.shift() ?? false;
      },
    },
  };
  const emit = async (name: string, event: object = {}) =>
    (await handlers.get(name)?.(event, ctx)) as never;
  const edit = (path: string, isError = false) =>
    emit("tool_result", {
      toolName: "write",
      input: { path },
      content: [{ type: "text", text: "written" }],
      isError,
    });
  const settle = () => emit("agent_before_settle", { outcome: "completed", entries: [] });
  await emit("session_start");
  await emit("before_agent_start");
  return { agentDir, cwd, ran, timeouts, asked, notes, emit, edit, settle };
}

type Patch = { content: { text: string }[] } | undefined;
type Boundary = { entries: { content: string }[]; continue?: boolean } | undefined;

test("new hooks run only once accepted, and are asked only once", async () => {
  const refused = await session(HOOKS, [false]);
  await refused.edit("a.sql");
  assert.deepEqual(refused.ran, []);
  const accepted = await session(HOOKS, [true], { dir: refused.agentDir });
  assert.deepEqual(accepted.ran, ["start"]);
  const again = await session(HOOKS, [], { dir: refused.agentDir });
  assert.deepEqual(again.asked, []);
  assert.deepEqual(again.ran, ["start"]);
  // A changed command is a new hook.
  const changed = [{ event: "session_start", command: ["other"] }];
  assert.deepEqual((await session(changed, [false], { dir: refused.agentDir })).ran, []);
});

test("without an interface nothing new runs or is recorded", async () => {
  const quiet = await session(HOOKS, [], { hasUI: false });
  assert.deepEqual(quiet.ran, []);
  assert.throws(() => readFileSync(join(quiet.agentDir, "harness-hooks.json")));
});

test("a failing after_edit hook reaches the model, with the file as one argument", async () => {
  const result = (line: string) =>
    line.startsWith("lint") ? { code: 1, stdout: "x".repeat(9000) } : { code: 0 };
  const s = await session(HOOKS, [true], { result });
  const patch = (await s.edit("my query.sql")) as Patch;
  assert.equal(s.ran.at(-1), `lint ${resolve(s.cwd, "my query.sql")}`);
  assert.match(patch?.content.at(-1)?.text ?? "", /lint[\s\S]*exit 1/);
  assert.ok((patch?.content.at(-1)?.text.length ?? 0) < 4200);
  assert.equal(await s.edit("a.py"), undefined);
  assert.equal(await s.edit("b.sql", true), undefined);
});

test("before_settle runs for a matching change, asks once, stops after the limit", async () => {
  const result = (line: string) => (line === "parse" ? { code: 1 } : { code: 0 });
  const s = await session(HOOKS, [true, true], { result });
  await s.edit("other.txt");
  assert.equal(await s.settle(), undefined);
  await s.edit("models/a.sql");
  for (let round = 0; round < MAX_ROUNDS; round++) {
    assert.equal(((await s.settle()) as Boundary)?.continue, true);
  }
  const last = (await s.settle()) as Boundary;
  assert.equal(last?.continue, undefined);
  assert.match(last?.entries[0]?.content ?? "", /still failing/);
  assert.equal(s.asked.length, 2);
  assert.equal(s.timeouts.at(-1), 300_000);
});

test("refused end hooks stay refused for the session", async () => {
  const s = await session(HOOKS, [true, false]);
  await s.edit("models/a.sql");
  await s.settle();
  await s.settle();
  assert.equal(s.ran.includes("parse"), false);
  assert.equal(s.asked.length, 2);
});

test("an untrusted folder runs only the notification", async () => {
  const s = await session(HOOKS, [true], { trusted: false });
  await s.edit("models/a.sql");
  await s.settle();
  await s.emit("agent_settled", { aborted: false });
  assert.deepEqual(s.ran, ["ring"]);
});

test("needs_attention runs on a question and at the end, not after Escape", async () => {
  const s = await session(HOOKS, [true]);
  s.ran.length = 0;
  await s.emit("ui_prompt_start");
  await s.emit("agent_settled", { aborted: false });
  await s.emit("agent_settled", { aborted: true });
  assert.deepEqual(s.ran, ["ring", "ring"]);
});

test("PI_HOOKS=0 disables all hooks", async () => {
  process.env.PI_HOOKS = "0";
  const s = await session(HOOKS, [true]);
  delete process.env.PI_HOOKS;
  assert.deepEqual([s.ran, s.asked], [[], []]);
});

test("a hook that cannot be understood makes the file invalid", () => {
  for (const hook of [
    { event: "later", command: ["a"] },
    { event: "after_edit", command: "ruff check" },
    { event: "after_edit", command: [] },
    { event: "after_edit", command: ["a", "--x={file}"] },
    { event: "after_edit", command: ["{file}"] },
    { event: "before_settle", command: ["a", "{file}"] },
    { event: "session_start", command: ["a"], match: "*" },
    { event: "after_edit", command: ["a"], timeout: 0 },
    { event: "after_edit", command: ["a"], shell: true },
  ]) {
    const found = parseRules(JSON.stringify({ hooks: [hook] }), "user");
    assert.equal(found.errors.length, 1, JSON.stringify(hook));
  }
});
