import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import verify, { MAX_ROUNDS } from "../../extensions/verify/index.ts";

type Result = { code: number; stdout?: string; stderr?: string; killed?: boolean };

const project = mkdtempSync(join(tmpdir(), "verify-"));
writeFileSync(join(project, "pyproject.toml"), "[project]\n");
const bare = mkdtempSync(join(tmpdir(), "verify-bare-"));
after(() => {
  rmSync(project, { recursive: true, force: true });
  rmSync(bare, { recursive: true, force: true });
});

/** The extension with a fake Pi. `answer` decides what each command returns. */
function load(answer: (line: string) => Result, over: Record<string, unknown> = {}) {
  const handlers = new Map<string, (event: unknown, ctx: unknown) => Promise<unknown>>();
  const ran: string[] = [];
  const notes: string[] = [];
  const pi = {
    on: (name: string, handler: (event: unknown, ctx: unknown) => Promise<unknown>) =>
      handlers.set(name, handler),
    exec: async (command: string, args: string[]) => {
      const line = [command, ...args].join(" ");
      ran.push(line);
      return { stdout: "", stderr: "", killed: false, ...answer(line) };
    },
  };
  verify(pi as never);
  const ctx = {
    cwd: project,
    isProjectTrusted: () => true,
    sessionManager: { getBranch: () => [] },
    ui: { notify: (text: string) => notes.push(text) },
    ...over,
  };
  const emit = async (name: string, event: object = {}) =>
    (await handlers.get(name)?.(event, ctx)) as never;
  const edit = (path = "a.py", isError = false) =>
    emit("tool_result", {
      toolName: "edit",
      input: { path },
      content: [{ type: "text", text: "edited" }],
      isError,
    });
  const settle = (outcome = "completed") => emit("agent_before_settle", { outcome, entries: [] });
  return { ran, notes, emit, edit, settle };
}

type Patch = { content: { text: string }[] } | undefined;
type Boundary = { entries: { content: string }[]; continue?: boolean } | undefined;

const ok = () => ({ code: 0 });
const failing = (tool: string) => (line: string) =>
  line.startsWith(`uv run ${tool}`) ? { code: 1, stdout: `${tool} says no` } : { code: 0 };

test("a lint error is added to the result of the edit", async () => {
  const pi = load((line) => (line.startsWith("uvx") ? { code: 1, stdout: "F821 x" } : ok()));
  const patch = (await pi.edit()) as Patch;
  assert.equal(patch?.content[0]?.text, "edited");
  assert.match(patch?.content[1]?.text ?? "", /F821 x/);
  assert.match(pi.ran[0] ?? "", /^uvx ruff@\d+\.\d+\.\d+ check .*-- .*a\.py$/);
});

test("clean files, other files and failed edits are left alone", async () => {
  const pi = load(ok);
  assert.equal(await pi.edit(), undefined);
  assert.equal(await pi.edit("notes.md"), undefined);
  assert.equal(await pi.edit("b.py", true), undefined);
  assert.equal(pi.ran.length, 1);
});

test("nothing runs at the end without an edited Python file", async () => {
  const pi = load(failing("pytest"));
  assert.equal(await pi.settle(), undefined);
  await pi.edit("notes.md");
  await pi.edit("../outside.py");
  assert.equal(await pi.settle(), undefined);
  assert.ok(!pi.ran.some((line) => line.startsWith("uv run")));
});

test("an aborted run is not checked", async () => {
  const pi = load(failing("pytest"));
  await pi.edit();
  assert.equal(await pi.settle("aborted"), undefined);
});

test("failures go back to the agent, and the loop stops at the limit", async () => {
  const pi = load(failing("pytest"));
  await pi.emit("before_agent_start");
  await pi.edit();
  for (let round = 0; round < MAX_ROUNDS; round++) {
    const back = (await pi.settle()) as Boundary;
    assert.equal(back?.continue, true);
    assert.match(back?.entries.at(-1)?.content ?? "", /pytest says no/);
  }
  const last = (await pi.settle()) as Boundary;
  assert.equal(last?.continue, undefined);
  assert.match(last?.entries.at(-1)?.content ?? "", /still failing/);
  assert.equal(await pi.settle(), undefined);

  // A new request from the user starts a new count.
  await pi.emit("before_agent_start");
  await pi.edit();
  assert.equal(((await pi.settle()) as Boundary)?.continue, true);
});

test("passing checks end the run, and are not repeated", async () => {
  const pi = load((line) => (line.startsWith("uv run pytest") ? { code: 5 } : { code: 0 }));
  await pi.edit();
  assert.equal(await pi.settle(), undefined);
  const count = pi.ran.length;
  assert.equal(await pi.settle(), undefined);
  assert.equal(pi.ran.length, count);
});

test("a tool the project does not have is reported, not sent as an error", async () => {
  const pi = load((line) =>
    line.startsWith("uv run mypy")
      ? { code: 2, stderr: "error: Failed to spawn: `mypy`" }
      : { code: 0 },
  );
  await pi.edit();
  assert.equal(await pi.settle(), undefined);
  assert.match(pi.notes.join(), /mypy/);
});

test("mypy without configured files checks the folder", async () => {
  const pi = load((line) =>
    line === "uv run mypy" ? { code: 2, stderr: "mypy: error: Missing target module" } : ok(),
  );
  await pi.edit();
  assert.equal(await pi.settle(), undefined);
  assert.ok(pi.ran.includes("uv run mypy ."));
});

test("a check that does not finish is a failure", async () => {
  const pi = load((line) =>
    line.startsWith("uv run pytest") ? { code: 143, killed: true } : ok(),
  );
  await pi.edit();
  const back = (await pi.settle()) as Boundary;
  assert.match(back?.entries.at(-1)?.content ?? "", /did not finish/);
});

test("untrusted projects, folders without pyproject and PI_VERIFY=0 run no project code", async () => {
  const untrusted = load(failing("pytest"), { isProjectTrusted: () => false });
  await untrusted.edit();
  assert.equal(await untrusted.settle(), undefined);
  assert.deepEqual(untrusted.ran, []);

  const plain = load(failing("pytest"), { cwd: bare });
  await plain.edit();
  assert.equal(await plain.settle(), undefined);
  assert.ok(!plain.ran.some((line) => line.startsWith("uv run")));

  process.env.PI_VERIFY = "0";
  try {
    const off = load(failing("pytest"));
    await off.edit();
    assert.equal(await off.settle(), undefined);
    assert.deepEqual(off.ran, []);
  } finally {
    delete process.env.PI_VERIFY;
  }
});

test("in learn mode, checks wait while a part is left for the user to write", async () => {
  const learning = [{ type: "custom", customType: "teach-mode", data: { mode: "learn" } }];
  let mode = learning;
  const pi = load(failing("pytest"), { sessionManager: { getBranch: () => mode } });
  writeFileSync(join(project, "todo.py"), "# TODO(you): add the numbers\n");
  await pi.edit("todo.py");
  assert.equal(await pi.settle(), undefined);
  assert.match(pi.notes.join(), /TODO\(you\)/);

  // Outside learn mode the marker changes nothing.
  mode = [];
  assert.equal(((await pi.settle()) as Boundary)?.continue, true);

  // Once the user has written the part, the checks run again.
  mode = learning;
  writeFileSync(join(project, "todo.py"), "total = 1\n");
  assert.equal(((await pi.settle()) as Boundary)?.continue, true);
});

const linting = (settings: string) => (line: string) => {
  if (line.includes("--show-settings")) return { code: 0, stdout: settings };
  if (line.includes("--select")) return { code: 0 };
  return line.includes("ruff") ? { code: 1, stdout: "UP017 style" } : ok();
};

test("without a ruff configuration, style advice is not passed on", async () => {
  const pi = load(linting("Resolved settings for: a.py\n"));
  assert.equal(await pi.edit(), undefined);
  assert.match(pi.ran.at(-1) ?? "", /--select E4,E7,E9,F -- .*a\.py$/);
  assert.equal(await pi.settle(), undefined);
  assert.ok(pi.ran.includes("uv run ruff check --select E4,E7,E9,F"));
});

test("a ruff configuration is followed as written", async () => {
  const pi = load(linting('Resolved settings for: a.py\nSettings path: "ruff.toml"\n'));
  const patch = (await pi.edit()) as Patch;
  assert.match(patch?.content[1]?.text ?? "", /UP017/);
  assert.equal(((await pi.settle()) as Boundary)?.continue, true);
  assert.ok(!pi.ran.some((line) => line.includes("--select")));
});
