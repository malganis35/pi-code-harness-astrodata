import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, describe, it } from "node:test";
import { collectDiff, MAX_DIFF_CHARS } from "../../extensions/review/diff.ts";
import { reviewerArgs, reviewerInput } from "../../extensions/review/reviewer.ts";

const base = mkdtempSync(join(tmpdir(), "review-"));
after(() => rmSync(base, { recursive: true, force: true }));

function repo(name: string) {
  const dir = join(base, name);
  execFileSync("git", ["init", "-q", "-b", "main", dir]);
  const git = (...args: string[]) =>
    execFileSync("git", ["-c", "user.name=t", "-c", "user.email=t@example.invalid", ...args], {
      cwd: dir,
      encoding: "utf8",
    });
  const write = (file: string, text: string) => writeFileSync(join(dir, file), text);
  return { dir, git, write };
}

describe("collectDiff", () => {
  const work = repo("work");
  before(() => {
    work.write("a.py", "one = 1\n");
    work.write(".env", "TOKEN=old-value\n");
    work.git("add", "-A", "-f");
    work.git("commit", "-q", "-m", "start");
    work.write("a.py", "one = 2\n");
    work.write(".env", "TOKEN=new-value\n");
    work.write("new.py", "added = True\n");
    work.write("bin.dat", "a\0b");
    work.write(".env.local", "KEY=untracked-value\n");
    symlinkSync(join(base, "outside.txt"), join(work.dir, "link.txt"));
    writeFileSync(join(base, "outside.txt"), "outside-content\n");
  });

  it("holds changed and new files, never secrets or link targets", async () => {
    const diff = await collectDiff(work.dir, undefined, base);
    assert.match(diff.text, /\+one = 2/);
    assert.match(diff.text, /\+added = True/);
    assert.match(diff.text, /bin\.dat/);
    for (const hidden of ["old-value", "new-value", "untracked-value", "outside-content"]) {
      assert.ok(!diff.text.includes(hidden), hidden);
    }
    assert.deepEqual(diff.skipped.sort(), [".env", ".env.local"]);
    assert.equal(diff.truncated, false);
  });

  it("compares with the point where the branch left the given one", async () => {
    const branched = repo("branched");
    branched.write("a.py", "one = 1\n");
    branched.git("add", "-A");
    branched.git("commit", "-q", "-m", "start");
    branched.git("switch", "-q", "-c", "topic");
    branched.write("b.py", "committed = 1\n");
    branched.git("add", "-A");
    branched.git("commit", "-q", "-m", "topic");
    assert.equal((await collectDiff(branched.dir, undefined, base)).text, "");
    assert.match((await collectDiff(branched.dir, "main", base)).text, /\+committed = 1/);
  });

  it("works before the first commit", async () => {
    const fresh = repo("fresh");
    fresh.write("a.py", "one = 1\n");
    assert.match((await collectDiff(fresh.dir, undefined, base)).text, /\+one = 1/);
  });

  it("refuses an unknown branch, an option and a folder without Git", async () => {
    await assert.rejects(collectDiff(work.dir, "nope", base), /unknown/);
    await assert.rejects(collectDiff(work.dir, "--output=x", base), /unknown/);
    await assert.rejects(collectDiff(base, undefined, base), /Git repository/);
  });

  it("cuts a very large change and says so", async () => {
    const big = repo("big");
    big.write("big.txt", "line\n".repeat(MAX_DIFF_CHARS / 4));
    const diff = await collectDiff(big.dir, undefined, base);
    assert.equal(diff.text.length, MAX_DIFF_CHARS);
    assert.equal(diff.truncated, true);
  });
});

describe("the reviewer process", () => {
  const args = reviewerArgs("openrouter/some/model", "low");
  const after = (flag: string) => args.flatMap((a, i) => (a === flag ? [args[i + 1]] : []));

  it("can only read", () => {
    assert.deepEqual(after("--tools"), ["read,grep,find,ls"]);
    for (const flag of ["--print", "--no-session", "--no-extensions", "--no-mcp", "--no-approve"]) {
      assert.ok(args.includes(flag), flag);
    }
  });

  it("keeps the guard and the privacy restriction", () => {
    const loaded = after("--extension").join(" ");
    assert.match(loaded, /guard[/\\]index\.ts/);
    assert.match(loaded, /openrouter-privacy\.ts/);
  });

  it("gets the project criteria, the diff and what was left out", () => {
    const diff = { text: "+x", skipped: [".env"], truncated: true };
    const input = reviewerInput(diff, "Check the joins.");
    for (const part of ["Check the joins.", "+x", ".env", "cut"]) assert.ok(input.includes(part));
    assert.match(reviewerInput({ ...diff, skipped: [], truncated: false }, undefined), /\+x/);
  });
});
