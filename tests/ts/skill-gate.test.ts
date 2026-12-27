import assert from "node:assert/strict";
import {
  cpSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, test } from "node:test";
import skillGate from "../../extensions/skill-gate/index.ts";

type Handler = (event: unknown, ctx: unknown) => Promise<unknown>;
type Scan = { code?: number; report?: unknown };

const report = (score: number, over: Record<string, unknown> = {}) => ({
  risk_assessment: { score },
  analysis_completeness: { is_complete: true, total_components: 1 },
  execution_successful: true,
  issues: [],
  ...over,
});

let home: string;
const KEYS = ["HOME", "USERPROFILE", "PI_CODING_AGENT_DIR"] as const;
const saved = KEYS.map((key) => [key, process.env[key]] as const);

beforeEach(() => {
  home = mkdtempSync(join(tmpdir(), "gate-"));
  Object.assign(process.env, {
    HOME: home,
    USERPROFILE: home,
    PI_CODING_AGENT_DIR: join(home, ".pi", "agent"),
  });
});
afterEach(() => {
  for (const [key, value] of saved) {
    if (value === undefined) delete process.env[key];
    else process.env[key] = value;
  }
  rmSync(home, { recursive: true, force: true });
});

const quarantined = (name: string) => join(home, ".agents", "skills-quarantine", name);
const installed = (name: string) => join(home, ".agents", "skills", name);

function skill(dir: string, body = "Do the thing.") {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, "SKILL.md"), `---\nname: x\ndescription: x\n---\n${body}\n`);
}

/** The extension with a fake Pi and a fake scanner. */
function load(scan: Scan = { report: report(0) }, answer = false, hasUI = true) {
  const handlers = new Map<string, Handler>();
  let command: ((args: string, ctx: unknown) => Promise<void>) | undefined;
  const notes: string[] = [];
  const asked: string[] = [];
  skillGate({
    on: (name: string, handler: Handler) => handlers.set(name, handler),
    registerCommand: (_name: string, options: { handler: never }) => {
      command = options.handler;
    },
    exec: async (_command: string, args: string[]) => {
      const output = args[args.indexOf("--output") + 1] ?? "";
      if (scan.report !== undefined) {
        const text = typeof scan.report === "string" ? scan.report : JSON.stringify(scan.report);
        writeFileSync(output, text);
      }
      return { code: scan.code ?? 0, stdout: "", stderr: "", killed: false };
    },
  } as never);
  const ctx = {
    cwd: home,
    hasUI,
    ui: {
      notify: (text: string) => notes.push(text),
      confirm: async (title: string) => {
        asked.push(title);
        return answer;
      },
    },
  };
  const emit = async (name: string, event: object) =>
    (await handlers.get(name)?.(event, ctx)) as never;
  const gate = async (name: string) => command?.(name, ctx);
  const read = (path: string) =>
    emit("tool_call", { toolName: "read", input: { path } }) as Promise<
      { block: boolean } | undefined
    >;
  /** The skills Pi would advertise to the model. */
  const advertised = async (names: string[]) => {
    const skills = names.map((name) => ({ name, baseDir: installed(name) }));
    await emit("before_agent_start", { systemPromptOptions: { skills } });
    return skills.map((item) => item.name);
  };
  return { notes, asked, emit, gate, read, advertised };
}

test("a low score activates the skill and empties the quarantine", async () => {
  const pi = load({ report: report(20) });
  skill(quarantined("good"));
  await pi.gate("good");
  assert.ok(existsSync(join(installed("good"), "SKILL.md")));
  assert.ok(!existsSync(quarantined("good")));
  assert.deepEqual(await pi.advertised(["good"]), ["good"]);
});

test("a middle score asks, and the answer decides", async () => {
  for (const [score, answer] of [
    [21, false],
    [50, true],
  ] as const) {
    const pi = load({ report: report(score) }, answer);
    skill(quarantined(`mid${score}`));
    await pi.gate(`mid${score}`);
    assert.equal(pi.asked.length, 1);
    assert.equal(existsSync(installed(`mid${score}`)), answer);
  }
});

test("without an interface a middle score is refused", async () => {
  const pi = load({ report: report(30) }, true, false);
  skill(quarantined("mid"));
  await pi.gate("mid");
  assert.ok(!existsSync(installed("mid")));
});

test("a high score, a scanner failure or an incomplete report blocks, with no question", async () => {
  const cases: Record<string, Scan> = {
    high: { report: report(51) },
    critical: { code: 1, report: report(10) },
    "no-scanner": { code: 127 },
    "no-report": {},
    garbled: { report: "not json" },
    partial: { report: report(0, { analysis_completeness: { is_complete: false } }) },
    empty: {
      report: report(0, { analysis_completeness: { is_complete: true, total_components: 0 } }),
    },
    failed: { report: report(0, { execution_successful: false }) },
    scoreless: { report: report(0, { risk_assessment: {} }) },
  };
  for (const [name, scan] of Object.entries(cases)) {
    const pi = load(scan, true);
    skill(quarantined(name));
    await pi.gate(name);
    assert.ok(!existsSync(installed(name)), name);
    assert.ok(existsSync(quarantined(name)), name);
    assert.deepEqual(pi.asked, [], name);
    assert.match(pi.notes.join(), /blocked/i, name);
  }
});

test("a folder without SKILL.md, a link or an odd name is refused", async () => {
  const pi = load();
  mkdirSync(quarantined("bare"), { recursive: true });
  await pi.gate("bare");
  skill(quarantined("linked"));
  symlinkSync(tmpdir(), join(quarantined("linked"), "out"), "junction");
  await pi.gate("linked");
  await pi.gate("../good");
  for (const name of ["bare", "linked"]) assert.ok(!existsSync(installed(name)), name);
});

test("a modified approved skill is blocked until it is scanned again", async () => {
  const pi = load();
  skill(quarantined("good"));
  await pi.gate("good");
  const file = join(installed("good"), "SKILL.md");
  assert.equal(await pi.read(file), undefined);

  writeFileSync(join(installed("good"), "extra.sh"), "echo changed\n");
  assert.equal((await pi.read(file))?.block, true);
  assert.deepEqual(await pi.advertised(["good"]), []);
  assert.deepEqual(await pi.emit("input", { text: "/skill:good now" }), { action: "handled" });
  const bash = { toolName: "bash", input: { command: `bash ${installed("good")}/extra.sh` } };
  assert.equal(((await pi.emit("tool_call", bash)) as { block: boolean }).block, true);
  await pi.emit("session_start", {});
  assert.match(pi.notes.at(-1) ?? "", /good/);

  await pi.gate("good");
  assert.equal(await pi.read(file), undefined);
});

test("a skill already installed is reported, and blocked once a scan refuses it", async () => {
  skill(installed("old"));
  const pi = load({ report: report(90) });
  await pi.emit("session_start", {});
  assert.match(pi.notes.join(), /not checked.*old/i);
  assert.equal(await pi.read(join(installed("old"), "SKILL.md")), undefined);
  await pi.gate("old");
  assert.equal((await pi.read(join(installed("old"), "SKILL.md")))?.block, true);
});

test("an installed skill that was never scanned is not replaced", async () => {
  skill(installed("same"), "Mine.");
  skill(quarantined("same"), "Other.");
  const pi = load();
  await pi.gate("same");
  assert.ok(existsSync(quarantined("same")));
});

test("an unreadable register blocks every installed skill", async () => {
  skill(installed("old"));
  writeFileSync(join(home, ".agents", "skill-gate.json"), "{");
  const pi = load();
  assert.equal((await pi.read(join(installed("old"), "SKILL.md")))?.block, true);
});

test("the model cannot install a skill or edit the register itself", async () => {
  const pi = load();
  for (const path of [
    join(installed("new"), "SKILL.md"),
    "~/.agents/skill-gate.json",
    join(home, ".pi", "agent", "skills", "new", "SKILL.md"),
  ]) {
    const result = await pi.emit("tool_call", { toolName: "write", input: { path } });
    assert.equal((result as { block?: boolean } | undefined)?.block, true, path);
  }
  const draft = { toolName: "write", input: { path: join(quarantined("new"), "SKILL.md") } };
  assert.equal(await pi.emit("tool_call", draft), undefined);
});

test("the fixtures are skills", () => {
  for (const name of ["tidy-changelog", "clean-build", "suspicious"]) {
    const source = new URL(`../fixtures/skills/${name}`, import.meta.url);
    cpSync(source, quarantined(name), { recursive: true });
    assert.ok(existsSync(join(quarantined(name), "SKILL.md")), name);
  }
});
