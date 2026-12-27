import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import btw from "../../extensions/btw/index.ts";
import diff from "../../extensions/diff/index.ts";
import { opener } from "../../skills/html-artifact/open.ts";

const repo = mkdtempSync(join(tmpdir(), "comfort-"));
const plain = mkdtempSync(join(tmpdir(), "comfort-plain-"));
after(() => {
  rmSync(repo, { recursive: true, force: true });
  rmSync(plain, { recursive: true, force: true });
});
execFileSync("git", ["init", "-q"], { cwd: repo });

type Command = (args: string, ctx: unknown) => Promise<void>;
type Answer = { content: object[]; stopReason: string; errorMessage?: string };

/** One extension with a fake Pi and a fake model. */
function load(extension: (pi: never) => void, answer?: Answer, over: object = {}) {
  let command: Command | undefined;
  const entries: { type: string; data: Record<string, unknown> }[] = [];
  const notes: string[] = [];
  const asked: string[] = [];
  extension({
    registerCommand: (_name: string, options: { handler: Command }) => {
      command = options.handler;
    },
    registerEntryRenderer: () => {},
    appendEntry: (type: string, data: Record<string, unknown>) => entries.push({ type, data }),
  } as never);
  const user = { role: "user", content: [{ type: "text", text: "we use polars" }], timestamp: 0 };
  const ctx = {
    cwd: repo,
    mode: "tui",
    model: { provider: "fake", id: "fake" },
    modelRegistry: {
      complete: async (_model: unknown, context: { messages: { content: unknown }[] }) => {
        asked.push(JSON.stringify(context));
        return answer;
      },
    },
    sessionManager: { buildSessionProjection: () => ({ messages: [user] }) },
    ui: { notify: (text: string) => notes.push(text), setStatus: () => {} },
    ...over,
  };
  return { entries, notes, asked, run: async (args = "") => command?.(args, ctx) };
}

const said = (text: string) => ({ content: [{ type: "text", text }], stopReason: "stop" });

test("/diff shows the change and leaves secret files out", async () => {
  writeFileSync(join(repo, "a.py"), "total = 1\n");
  writeFileSync(join(repo, ".env"), "TOKEN=placeholder-value\n");
  const pi = load(diff);
  await pi.run();
  assert.equal(pi.entries.length, 1);
  assert.match(String(pi.entries[0]?.data.text), /\+total = 1/);
  assert.doesNotMatch(JSON.stringify(pi.entries), /placeholder-value/);
  assert.deepEqual(pi.entries[0]?.data.skipped, [".env"]);
});

test("/diff outside a repository says so", async () => {
  const pi = load(diff, undefined, { cwd: plain });
  await pi.run();
  assert.match(pi.notes.join(), /not a Git repository/);
  assert.deepEqual(pi.entries, []);
});

test("/btw answers from the conversation and keeps the answer out of it", async () => {
  const pi = load(btw, said("Polars."));
  await pi.run("which library?");
  assert.match(pi.asked[0] ?? "", /we use polars/);
  assert.match(pi.asked[0] ?? "", /which library\?/);
  assert.deepEqual(pi.entries, [
    { type: "btw", data: { question: "which library?", answer: "Polars." } },
  ]);
});

test("/btw without a question or a model, or with a failing model, adds nothing", async () => {
  const empty = load(btw, said("x"));
  await empty.run("  ");
  assert.match(empty.notes.join(), /\/btw <question>/);
  const none = load(btw, said("x"), { model: undefined });
  await none.run("q");
  const failed = load(btw, { content: [], stopReason: "error", errorMessage: "no credit" });
  await failed.run("q");
  assert.match(failed.notes.join(), /no credit/);
  for (const pi of [empty, none, failed]) assert.deepEqual(pi.entries, []);
});

test("the page opens with the command of each system", () => {
  const file = "/tmp/a page.html";
  assert.deepEqual(opener("darwin", {}, file), ["open", [file]]);
  assert.deepEqual(opener("linux", {}, file), ["xdg-open", [file]]);
  assert.deepEqual(opener("win32", {}, file), ["rundll32", ["url.dll,FileProtocolHandler", file]]);
  assert.deepEqual(opener("linux", { WSL_DISTRO_NAME: "Ubuntu" }, file), ["wslview", [file]]);
});
