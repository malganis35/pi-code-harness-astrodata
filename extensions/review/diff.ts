/** The change to review, as text. Secret files are named but never included. */
import { execFile } from "node:child_process";
import { lstatSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { promisify } from "node:util";
import { decide } from "../guard/rules.ts";

export const MAX_DIFF_CHARS = 150_000;
/** Git's empty tree, the base of a repository without commits. */
const EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904";

export interface Diff {
  text: string;
  /** Secret files that changed and were left out. */
  skipped: string[];
  truncated: boolean;
}

const run = promisify(execFile);

async function git(cwd: string, args: string[]): Promise<string> {
  const { stdout } = await run("git", ["--literal-pathspecs", ...args], {
    cwd,
    maxBuffer: 64 * 1024 * 1024,
  });
  return stdout;
}

const names = (output: string): string[] => output.split("\0").filter(Boolean);

/** The revision to compare the working files with. */
async function startPoint(root: string, base: string | undefined): Promise<string> {
  const exists = (rev: string) =>
    git(root, ["rev-parse", "--verify", "--quiet", `${rev}^{commit}`]).then(
      () => true,
      () => false,
    );
  if (base === undefined) return (await exists("HEAD")) ? "HEAD" : EMPTY_TREE;
  if (base.startsWith("-") || !(await exists(base))) throw new Error(`unknown revision: ${base}`);
  return (await git(root, ["merge-base", base, "HEAD"])).trim();
}

/** A new file, written as a diff. Links and binary content are only named. */
function newFile(root: string, path: string): string {
  const header = `diff --git a/${path} b/${path}\nnew file\n`;
  const stat = lstatSync(join(root, path));
  if (!stat.isFile() || stat.size > 4 * MAX_DIFF_CHARS) return `${header}(content not shown)\n`;
  const content = readFileSync(join(root, path), "utf8");
  if (content.includes("\0")) return `${header}(binary file)\n`;
  return `${header}+++ b/${path}\n${content.replace(/\n$/, "").replace(/^/gm, "+")}\n`;
}

export async function collectDiff(
  cwd: string,
  base: string | undefined,
  home: string,
): Promise<Diff> {
  const root = await git(cwd, ["rev-parse", "--show-toplevel"]).then(
    (out) => out.trim(),
    () => {
      throw new Error("not a Git repository");
    },
  );
  const from = await startPoint(root, base);
  const flags = ["--no-ext-diff", "--no-textconv", "--no-renames", "--no-color"];
  const changed = names(await git(root, ["diff", ...flags, "--name-only", "-z", from]));
  const untracked = names(await git(root, ["ls-files", "--others", "--exclude-standard", "-z"]));

  const isSecret = (path: string) =>
    decide("read", { path }, { cwd: root, home }).action === "block";
  const tracked = changed.filter((path) => !isSecret(path));
  let text = tracked.length ? await git(root, ["diff", ...flags, from, "--", ...tracked]) : "";
  for (const path of untracked) {
    if (!isSecret(path)) text += newFile(root, path);
  }
  return {
    text: text.slice(0, MAX_DIFF_CHARS),
    skipped: [...changed, ...untracked].filter(isSecret),
    truncated: text.length > MAX_DIFF_CHARS,
  };
}
